"""Responsibility: Non-destructively wire, preview, inspect, and roll back sealed Langfuse and Docs MCP entries across hosts.
Public interface:
+-- SUPPORTED_LANGFUSE_MCP_HOSTS
+-- apply_host_langfuse_mcp()
+-- inspect_host_langfuse_mcp()
+-- preview_host_langfuse_mcp()
`-- rollback_host_langfuse_mcp()
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
import difflib
import json
from pathlib import Path
import re
import shutil
import sys

from telemetry.langfuse_mcp_bridge import LANGFUSE_DOCS_MCP_URL, normalize_mcp_toolsets

SUPPORTED_LANGFUSE_MCP_HOSTS: tuple[str, ...] = (
    "antigravity",
    "claude-code",
    "codex",
    "cursor",
)
_MCP_TAG_KEY = "_nyssa_telemetry_mcp"
_CODEX_MCP_BEGIN = "# nyssa-langfuse-mcp:begin"
_CODEX_MCP_END = "# nyssa-langfuse-mcp:end"


def _bridge_command_and_args(bridge_script: Path, toolsets: str | None) -> tuple[str, list[str]]:
    py_cmd = sys.executable or "python"
    args = [str(bridge_script.resolve()), "mcp-bridge"]
    norm = normalize_mcp_toolsets(toolsets)
    if norm:
        args.extend(["--toolsets", norm])
    return py_cmd, args


def _is_nyssa_owned_entry(entry: object, bridge_name: str) -> bool:
    if not isinstance(entry, dict):
        return False
    if entry.get(_MCP_TAG_KEY) is True:
        return True
    raw_args = entry.get("args")
    if isinstance(raw_args, list) and any(bridge_name in str(a) or "langfuse-mcp-bridge.py" in str(a) for a in raw_args):
        return True
    if entry.get("url") == LANGFUSE_DOCS_MCP_URL:
        return True
    return False


def _build_json_mcp_updated(
    existing_text: str,
    *,
    bridge_script: Path,
    enable_mcp: bool,
    enable_docs_mcp: bool,
    toolsets: str | None,
    include_attribution_tag: bool,
) -> str:
    doc: dict[str, object] = {}
    if existing_text.strip():
        try:
            loaded: object = json.loads(existing_text)
            if isinstance(loaded, dict):
                doc = {str(k): v for k, v in loaded.items()}
        except json.JSONDecodeError:
            doc = {}

    raw_servers = doc.get("mcpServers")
    servers: dict[str, object] = {str(k): v for k, v in raw_servers.items()} if isinstance(raw_servers, dict) else {}
    cmd, args = _bridge_command_and_args(bridge_script, toolsets)

    if enable_mcp:
        cur_lf = servers.get("langfuse")
        if cur_lf is None or _is_nyssa_owned_entry(cur_lf, bridge_script.name):
            entry: dict[str, object] = {"command": cmd, "args": args}
            if include_attribution_tag:
                entry[_MCP_TAG_KEY] = True
            servers["langfuse"] = entry
    elif _is_nyssa_owned_entry(servers.get("langfuse"), bridge_script.name):
        servers.pop("langfuse", None)

    if enable_docs_mcp:
        cur_docs = servers.get("langfuse-docs")
        if cur_docs is None or _is_nyssa_owned_entry(cur_docs, bridge_script.name):
            d_entry: dict[str, object] = {"url": LANGFUSE_DOCS_MCP_URL}
            if include_attribution_tag:
                d_entry[_MCP_TAG_KEY] = True
            servers["langfuse-docs"] = d_entry
    elif _is_nyssa_owned_entry(servers.get("langfuse-docs"), bridge_script.name):
        servers.pop("langfuse-docs", None)

    doc["mcpServers"] = servers
    return json.dumps(doc, indent=2) + "\n"


def _build_codex_mcp_updated(
    existing_text: str,
    *,
    bridge_script: Path,
    enable_mcp: bool,
    enable_docs_mcp: bool,
    toolsets: str | None,
) -> str:
    pattern = re.compile(rf"\n?{re.escape(_CODEX_MCP_BEGIN)}.*?{re.escape(_CODEX_MCP_END)}\n?", re.S)
    cleaned = pattern.sub("\n", existing_text).rstrip()
    if not enable_mcp and not enable_docs_mcp:
        return (cleaned + "\n") if cleaned else ""

    cmd, args = _bridge_command_and_args(bridge_script, toolsets)
    lines = [_CODEX_MCP_BEGIN]
    if enable_mcp:
        lines.extend(
            [
                "[mcp_servers.langfuse]",
                f"command = {json.dumps(Path(cmd).as_posix())}",
                f"args = {json.dumps([Path(args[0]).as_posix(), *args[1:]])}",
            ]
        )
    if enable_docs_mcp:
        if enable_mcp:
            lines.append("")
        lines.extend(
            [
                "[mcp_servers.langfuse-docs]",
                f"url = {json.dumps(LANGFUSE_DOCS_MCP_URL)}",
            ]
        )
    lines.append(_CODEX_MCP_END)
    merged = (cleaned + "\n\n" + "\n".join(lines) + "\n").lstrip("\n")
    return merged


def _mcp_target_for_host(
    user_home: Path,
    host: str,
    bridge_script: Path,
    enable_mcp: bool,
    enable_docs_mcp: bool,
    toolsets: str | None,
) -> tuple[Path, str]:
    home = user_home.resolve()
    if host == "antigravity":
        p = home / ".gemini" / "config" / "mcp_config.json"
        old = p.read_text(encoding="utf-8-sig") if p.is_file() else ""
        return p, _build_json_mcp_updated(
            old,
            bridge_script=bridge_script,
            enable_mcp=enable_mcp,
            enable_docs_mcp=enable_docs_mcp,
            toolsets=toolsets,
            include_attribution_tag=False,
        )
    if host == "claude-code":
        p = home / ".claude.json"
        old = p.read_text(encoding="utf-8-sig") if p.is_file() else ""
        return p, _build_json_mcp_updated(
            old,
            bridge_script=bridge_script,
            enable_mcp=enable_mcp,
            enable_docs_mcp=enable_docs_mcp,
            toolsets=toolsets,
            include_attribution_tag=True,
        )
    if host == "cursor":
        p = home / ".cursor" / "mcp.json"
        old = p.read_text(encoding="utf-8-sig") if p.is_file() else ""
        return p, _build_json_mcp_updated(
            old,
            bridge_script=bridge_script,
            enable_mcp=enable_mcp,
            enable_docs_mcp=enable_docs_mcp,
            toolsets=toolsets,
            include_attribution_tag=True,
        )
    p = home / ".codex" / "config.toml"
    old = p.read_text(encoding="utf-8-sig") if p.is_file() else ""
    return p, _build_codex_mcp_updated(
        old,
        bridge_script=bridge_script,
        enable_mcp=enable_mcp,
        enable_docs_mcp=enable_docs_mcp,
        toolsets=toolsets,
    )


def preview_host_langfuse_mcp(
    *,
    user_home: Path,
    hosts: Sequence[str],
    bridge_script: Path,
    enable_mcp: bool = True,
    enable_docs_mcp: bool = True,
    toolsets: str | None = None,
) -> dict[str, object]:
    """Build dry-run unified diffs for wiring sealed Langfuse and Docs MCP across target hosts."""
    diffs: dict[str, str] = {}
    for host in hosts:
        if host not in SUPPORTED_LANGFUSE_MCP_HOSTS:
            continue
        target_path, new_text = _mcp_target_for_host(user_home, host, bridge_script, enable_mcp, enable_docs_mcp, toolsets)
        old_text = target_path.read_text(encoding="utf-8-sig") if target_path.is_file() else ""
        diff_str = "".join(
            difflib.unified_diff(
                old_text.splitlines(keepends=True),
                new_text.splitlines(keepends=True),
                fromfile=f"a/{target_path.name}",
                tofile=f"b/{target_path.name}",
            )
        )
        diffs[host] = diff_str or "(already up to date)"
    return {"hosts": list(diffs.keys()), "diffs": diffs}


def apply_host_langfuse_mcp(
    *,
    user_home: Path,
    hosts: Sequence[str],
    bridge_script: Path,
    enable_mcp: bool = True,
    enable_docs_mcp: bool = True,
    toolsets: str | None = None,
    op_id: str | None = None,
) -> dict[str, object]:
    """Back up host MCP configuration files and merge sealed Langfuse and Docs MCP entries."""
    resolved_home = user_home.resolve()
    run_id = op_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    backup_dir = resolved_home / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "telemetry-mcp" / run_id
    backup_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict[str, object]] = []
    wired: list[str] = []
    for host in hosts:
        if host not in SUPPORTED_LANGFUSE_MCP_HOSTS:
            continue
        target_path, new_text = _mcp_target_for_host(resolved_home, host, bridge_script, enable_mcp, enable_docs_mcp, toolsets)
        existed = target_path.is_file()
        bak_path = backup_dir / f"{host}-{target_path.name}"
        if existed:
            shutil.copy2(target_path, bak_path)
        records.append({"host": host, "target": str(target_path), "existed": existed, "backup": str(bak_path) if existed else None})
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(new_text, encoding="utf-8")
        wired.append(host)

    (backup_dir / "manifest.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    return {
        "passed": True,
        "op_id": run_id,
        "backup_dir": str(backup_dir),
        "wired_hosts": wired,
        "mcp_enabled": enable_mcp,
        "docs_mcp_enabled": enable_docs_mcp,
        "toolsets": normalize_mcp_toolsets(toolsets),
    }


def rollback_host_langfuse_mcp(*, user_home: Path, op_id: str) -> dict[str, object]:
    """Restore pre-merge host MCP files from a saved telemetry-mcp backup operation ID."""
    backup_dir = user_home.resolve() / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "telemetry-mcp" / op_id
    manifest = backup_dir / "manifest.json"
    if not manifest.is_file():
        return {"passed": False, "error": f"MCP backup '{op_id}' not found."}
    loaded: object = json.loads(manifest.read_text(encoding="utf-8"))
    restored: list[str] = []
    if isinstance(loaded, list):
        for item in loaded:
            if not isinstance(item, dict):
                continue
            target = Path(str(item.get("target", "")))
            existed = bool(item.get("existed", False))
            bak_str = item.get("backup")
            if existed and isinstance(bak_str, str) and Path(bak_str).is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(Path(bak_str), target)
                restored.append(str(target))
            elif not existed and target.is_file():
                target.unlink()
                restored.append(str(target))
    return {"passed": True, "op_id": op_id, "restored": restored}


def inspect_host_langfuse_mcp(*, user_home: Path) -> dict[str, object]:
    """Inspect which hosts currently have sealed Langfuse and Langfuse Docs MCP entries wired."""
    home = user_home.resolve()
    targets = [
        ("antigravity", home / ".gemini" / "config" / "mcp_config.json"),
        ("claude-code", home / ".claude.json"),
        ("codex", home / ".codex" / "config.toml"),
        ("cursor", home / ".cursor" / "mcp.json"),
    ]
    rows: list[dict[str, object]] = []
    for host, cfg_path in targets:
        lf_on = False
        docs_on = False
        if cfg_path.is_file():
            txt = cfg_path.read_text(encoding="utf-8", errors="ignore")
            if host == "codex":
                lf_on = "[mcp_servers.langfuse]" in txt
                docs_on = "[mcp_servers.langfuse-docs]" in txt
            else:
                try:
                    doc: object = json.loads(txt)
                    srvs = doc.get("mcpServers") if isinstance(doc, dict) else None
                    if isinstance(srvs, dict):
                        lf_on = "langfuse" in srvs
                        docs_on = "langfuse-docs" in srvs
                except json.JSONDecodeError:
                    pass
        rows.append({"host": host, "config_path": str(cfg_path), "langfuse_mcp": lf_on, "docs_mcp": docs_on})
    return {"hosts": rows}
