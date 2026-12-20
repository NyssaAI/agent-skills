"""Responsibility: Stateless Stdio-to-Streamable-HTTP MCP bridge and sealed @langfuse/cli credential broker for Langfuse.
Public interface:
+-- LANGFUSE_DOCS_MCP_URL
+-- build_langfuse_mcp_endpoint(base_url, toolsets)
+-- forward_mcp_jsonrpc_line(raw_line)
+-- load_sealed_langfuse_mcp_connection(user_home, repo_root, toolsets_override, env)
+-- normalize_mcp_toolsets(raw_toolsets)
+-- probe_langfuse_mcp_initialize()
+-- run_sealed_langfuse_cli(cli_args)
`-- serve_langfuse_mcp_stdio()
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from typing import TextIO
import urllib.error
import urllib.request

from telemetry.otel_config import APPLICATION_NAME, resolve_otel_secret
from telemetry.span_payload import redact_sensitive_text

LANGFUSE_DOCS_MCP_URL = "https://langfuse.com/api/mcp"
_TOOLSET_SLUG_RE = re.compile(r"^[a-z][a-z0-9_]{1,31}$")
McpHttpCall = Callable[[str, dict[str, str], bytes], tuple[int, str, dict[str, str]]]


def normalize_mcp_toolsets(raw_toolsets: str | None) -> str:
    """Sanitize a comma-separated ?toolsets= list to valid lowercase Langfuse toolset identifiers."""
    if not raw_toolsets:
        return ""
    slugs: list[str] = []
    for part in raw_toolsets.split(","):
        clean = part.strip().lower()
        if clean and _TOOLSET_SLUG_RE.match(clean) and clean not in slugs:
            slugs.append(clean)
    return ",".join(slugs)


def build_langfuse_mcp_endpoint(base_url: str, toolsets: str | None = None) -> str:
    """Construct the Langfuse Streamable HTTP MCP URL with optional ?toolsets= filtering."""
    clean_base = (base_url.strip() or "https://us.cloud.langfuse.com").rstrip("/")
    endpoint = clean_base if clean_base.endswith("/api/public/mcp") else f"{clean_base}/api/public/mcp"
    norm = normalize_mcp_toolsets(toolsets)
    return f"{endpoint}?toolsets={norm}" if norm else endpoint


def _load_langfuse_cfg(user_home: Path, repo_root: Path | None) -> dict[str, object]:
    roots = [user_home.resolve() / ".nyssa-ai"]
    if repo_root is not None and repo_root.resolve() != user_home.resolve():
        roots.append(repo_root.resolve() / ".nyssa-ai")
    merged: dict[str, object] = {}
    for root in roots:
        cfg_path = root / APPLICATION_NAME / "config.json"
        if not cfg_path.is_file():
            continue
        try:
            loaded: object = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(loaded, dict) and isinstance(loaded.get("telemetry"), dict):
            lf = loaded["telemetry"].get("langfuse")
            if isinstance(lf, dict):
                merged.update({str(k): v for k, v in lf.items()})
    return merged


def load_sealed_langfuse_mcp_connection(
    user_home: Path,
    repo_root: Path | None = None,
    toolsets_override: str | None = None,
    env: Mapping[str, str] | None = None,
) -> tuple[str, str]:
    """Resolve (mcp_endpoint_url, secret_key) in memory from layered config and sealed otel.json."""
    active_env = env if env is not None else os.environ
    lf_cfg = _load_langfuse_cfg(user_home, repo_root)
    base_url = active_env.get("LANGFUSE_BASE_URL") or active_env.get("LANGFUSE_HOST") or str(lf_cfg.get("baseUrl") or "https://us.cloud.langfuse.com")
    toolsets = toolsets_override if toolsets_override is not None else str(lf_cfg.get("mcpToolsets") or "")
    secret = active_env.get("LANGFUSE_SECRET_KEY") or resolve_otel_secret(user_home.resolve(), "langfuse_secret_key", env=active_env) or ""
    return build_langfuse_mcp_endpoint(base_url, toolsets), secret.strip()


def _default_mcp_http_call(url: str, headers: dict[str, str], body: bytes) -> tuple[int, str, dict[str, str]]:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
            return int(resp.status), resp.read().decode("utf-8", errors="replace"), {str(k): str(v) for k, v in resp.headers.items()}
    except urllib.error.HTTPError as err:
        try:
            err_text = err.read().decode("utf-8", errors="replace")[:300]
        except OSError:
            err_text = str(err.reason)
        return int(err.code), err_text, {}


def _parse_sse_or_json_body(raw_body: str, content_type: str) -> list[dict[str, object]]:
    clean = raw_body.strip()
    if not clean:
        return []
    if "text/event-stream" in content_type.lower() or clean.startswith(("event:", "data:")):
        blocks: list[str] = []
        cur: list[str] = []
        for ln in clean.splitlines():
            if not ln.strip():
                if cur:
                    blocks.append("\n".join(cur).strip())
                    cur.clear()
            elif ln.startswith("data:"):
                cur.append(ln[5:].lstrip())
        if cur:
            blocks.append("\n".join(cur).strip())
        out: list[dict[str, object]] = []
        for blk in blocks:
            try:
                parsed: object = json.loads(blk)
                if isinstance(parsed, list):
                    out.extend(x for x in parsed if isinstance(x, dict))
                elif isinstance(parsed, dict):
                    out.append(parsed)
            except json.JSONDecodeError:
                continue
        return out
    parsed_json: object = json.loads(clean)
    if isinstance(parsed_json, list):
        return [x for x in parsed_json if isinstance(x, dict)]
    return [parsed_json] if isinstance(parsed_json, dict) else []


def _rpc_err(msg_id: object, code: int, message: str) -> list[dict[str, object]]:
    return [{"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": redact_sensitive_text(message)}}]


def forward_mcp_jsonrpc_line(
    raw_line: str,
    *,
    endpoint: str,
    secret_key: str,
    session_id: str | None = None,
    http_call: McpHttpCall | None = None,
) -> tuple[list[dict[str, object]], str | None]:
    """Forward one newline-delimited JSON-RPC frame to Langfuse Streamable HTTP MCP with strict redaction."""
    line = raw_line.strip()
    if not line:
        return [], session_id
    try:
        msg: object = json.loads(line)
    except json.JSONDecodeError:
        return [], session_id
    if not isinstance(msg, dict):
        return [], session_id

    is_request = "id" in msg
    msg_id = msg.get("id")
    if not secret_key:
        return (_rpc_err(msg_id, -32001, "No sealed langfuse_secret_key found in ~/.nyssa-ai/agent-skills/otel.json") if is_request else []), session_id

    headers = {
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "User-Agent": "nyssa-ai-langfuse-mcp-bridge/1.0",
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id

    caller = http_call if http_call is not None else _default_mcp_http_call
    try:
        code, resp_body, resp_headers = caller(endpoint, headers, line.encode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return (_rpc_err(msg_id, -32003, f"Langfuse MCP transport error: {exc}") if is_request else []), session_id

    next_sid = resp_headers.get("Mcp-Session-Id") or resp_headers.get("mcp-session-id") or session_id
    if not (200 <= code < 300):
        return (_rpc_err(msg_id, -32002, f"Langfuse MCP HTTP {code}: {resp_body[:240]}") if is_request else []), next_sid

    ctype = resp_headers.get("Content-Type") or resp_headers.get("content-type") or ""
    try:
        return _parse_sse_or_json_body(resp_body, ctype), next_sid
    except json.JSONDecodeError:
        return [], next_sid


def probe_langfuse_mcp_initialize(
    *,
    user_home: Path,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
    http_call: McpHttpCall | None = None,
) -> dict[str, object]:
    """Verify live Langfuse MCP Streamable HTTP read/eval connectivity via an initialize handshake."""
    endpoint, secret = load_sealed_langfuse_mcp_connection(user_home, repo_root=repo_root, env=env)
    if not secret:
        return {"sink": "langfuse-mcp", "endpoint": endpoint, "delivered": False, "status_code": 0, "latency_ms": 0, "guidance": "Seal LANGFUSE_SECRET_KEY first."}
    init_req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "nyssa-validate", "version": "1.0"}}})
    caller = http_call if http_call is not None else _default_mcp_http_call
    t0 = time.perf_counter()
    try:
        code, body, _ = caller(endpoint, {"Authorization": f"Bearer {secret}", "Content-Type": "application/json", "Accept": "application/json, text/event-stream"}, init_req.encode("utf-8"))
        elapsed = int((time.perf_counter() - t0) * 1000)
        ok = 200 <= code < 300 and '"protocolVersion"' in body
        guidance = "" if ok else ("Verify sealed LANGFUSE_SECRET_KEY." if code in {401, 403} else f"MCP handshake HTTP {code}.")
        return {"sink": "langfuse-mcp", "endpoint": endpoint, "delivered": ok, "status_code": code, "latency_ms": elapsed, "guidance": guidance}
    except Exception as exc:  # noqa: BLE001
        return {"sink": "langfuse-mcp", "endpoint": endpoint, "delivered": False, "status_code": 0, "latency_ms": int((time.perf_counter() - t0) * 1000), "guidance": redact_sensitive_text(f"MCP connection failed ({type(exc).__name__}).")}


def serve_langfuse_mcp_stdio(
    *,
    user_home: Path,
    repo_root: Path | None = None,
    toolsets: str | None = None,
    in_stream: TextIO | None = None,
    out_stream: TextIO | None = None,
    http_call: McpHttpCall | None = None,
) -> int:
    """Serve the stateless Stdio-to-Streamable-HTTP MCP loop resolving sealed keys per frame."""
    reader = in_stream if in_stream is not None else io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8")
    writer = out_stream if out_stream is not None else io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", newline="\n")
    session_id: str | None = None
    for raw_line in reader:
        endpoint, secret = load_sealed_langfuse_mcp_connection(user_home, repo_root=repo_root, toolsets_override=toolsets)
        responses, session_id = forward_mcp_jsonrpc_line(raw_line, endpoint=endpoint, secret_key=secret, session_id=session_id, http_call=http_call)
        for item in responses:
            writer.write(json.dumps(item, separators=(",", ":"), ensure_ascii=False) + "\n")
            writer.flush()
    return 0


def run_sealed_langfuse_cli(
    cli_args: Sequence[str],
    *,
    user_home: Path,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    """Execute npx @langfuse/cli with sealed credentials injected strictly into child process memory."""
    active_env = dict(env if env is not None else os.environ)
    lf_cfg = _load_langfuse_cfg(user_home, repo_root)
    base_url = (active_env.get("LANGFUSE_BASE_URL") or active_env.get("LANGFUSE_HOST") or str(lf_cfg.get("baseUrl") or "https://us.cloud.langfuse.com")).rstrip("/")
    pk = active_env.get("LANGFUSE_PUBLIC_KEY") or resolve_otel_secret(user_home.resolve(), "langfuse_public_key", env=active_env) or ""
    sk = active_env.get("LANGFUSE_SECRET_KEY") or resolve_otel_secret(user_home.resolve(), "langfuse_secret_key", env=active_env) or ""
    if not sk:
        sys.stderr.write("Error: No sealed langfuse_secret_key configured in ~/.nyssa-ai/agent-skills/otel.json.\n")
        return 2
    npx_bin = shutil.which("npx.cmd") or shutil.which("npx")
    if not npx_bin:
        sys.stderr.write("Error: npx is not installed on PATH; cannot launch @langfuse/cli.\n")
        return 127
    child_env = {**active_env, "LANGFUSE_PUBLIC_KEY": pk, "LANGFUSE_SECRET_KEY": sk, "LANGFUSE_BASE_URL": base_url, "LANGFUSE_HOST": base_url}
    proc = subprocess.run([npx_bin, "--yes", "@langfuse/cli", *[a for a in cli_args if a != "--"]], env=child_env, check=False)  # noqa: S603
    return int(proc.returncode)
