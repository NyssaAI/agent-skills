"""Responsibility: Multi-store telemetry view-model builder, narrow status renderer, and sink configurator with sealed Langfuse MCP wiring.
Public interface:
+-- build_telemetry_viewmodel()
+-- configure_telemetry_sink()
+-- main(argv)
+-- parse_telemetry_env_block(raw_text)
`-- render_telemetry_status_markdown(vm)
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import json
from pathlib import Path

from telemetry.capture_rules import discover_installed_plugins, load_capture_rules
from telemetry.env_parser import parse_telemetry_env_block as parse_telemetry_env_block
from telemetry.host_hooks import inspect_host_telemetry_hooks
from telemetry.host_mcp import SUPPORTED_LANGFUSE_MCP_HOSTS, apply_host_langfuse_mcp, inspect_host_langfuse_mcp
from telemetry.langfuse_companion import inspect_langfuse_skill_channels
from telemetry.langfuse_mcp_bridge import normalize_mcp_toolsets
from telemetry.otel_config import APPLICATION_NAME, register_otel_namespace, resolve_otel_secret
from telemetry.transcript_backfill import discover_historical_transcripts


def _mask_token(secret: str | None) -> str:
    if not secret:
        return "(not set)"
    clean = secret.strip()
    if len(clean) <= 8:
        return "[SEALED ***]"
    return f"[SEALED {clean[:6]}..{clean[-2:]}]"


def _default_bridge_script(user_home: Path) -> Path:
    repo_candidate = Path(__file__).resolve().parents[2] / "skills" / "agent-telemetry" / "scripts" / "otel_traces.py"
    if repo_candidate.is_file():
        return repo_candidate
    for rel in (".gemini/config/plugins/agent-skills", ".claude/plugins/agent-skills", ".codex/plugins/agent-skills", ".cursor/plugins/agent-skills"):
        cand = user_home.resolve() / rel / "skills" / "agent-telemetry" / "scripts" / "otel_traces.py"
        if cand.is_file():
            return cand
    return repo_candidate


def _detect_present_mcp_hosts(user_home: Path) -> list[str]:
    home = user_home.resolve()
    present: list[str] = []
    markers = [
        ("antigravity", home / ".gemini"),
        ("claude-code", home / ".claude"),
        ("codex", home / ".codex"),
        ("cursor", home / ".cursor"),
    ]
    for host_slug, marker in markers:
        if marker.exists():
            present.append(host_slug)
    return present


def configure_telemetry_sink(
    *,
    user_home: Path,
    sink: str,
    url: str | None = None,
    public_key: str | None = None,
    secret_key: str | None = None,
    api_key: str | None = None,
    env_block: str | None = None,
    enable_mcp: bool = True,
    enable_docs_mcp: bool = True,
    mcp_toolsets: str | None = None,
    wire_mcp_hosts: Sequence[str] | None = None,
    bridge_script: Path | None = None,
) -> dict[str, object]:
    """Enable telemetry in Global config.json, seal sink credentials in otel.json, and wire sealed Langfuse MCP."""
    parsed = parse_telemetry_env_block(env_block) if env_block and env_block.strip() else {}
    url = url or parsed.get("url")
    public_key = public_key or parsed.get("public_key")
    secret_key = secret_key or parsed.get("secret_key")
    api_key = api_key or parsed.get("api_key")
    home = user_home.resolve()
    cfg_path = home / ".nyssa-ai" / APPLICATION_NAME / "config.json"
    doc: dict[str, object] = {}
    if cfg_path.is_file():
        try:
            loaded: object = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                doc = {str(k): v for k, v in loaded.items()}
        except (OSError, json.JSONDecodeError):
            doc = {}

    raw_tel = doc.get("telemetry")
    tel: dict[str, object] = {str(k): v for k, v in raw_tel.items()} if isinstance(raw_tel, dict) else {}
    tel["enabled"] = True

    secrets_to_seal: dict[str, str] = {}
    clean_sink = sink.strip().lower()
    norm_toolsets = normalize_mcp_toolsets(mcp_toolsets)
    if clean_sink == "langfuse":
        prev_lf = tel.get("langfuse") if isinstance(tel.get("langfuse"), dict) else {}
        assert isinstance(prev_lf, dict)
        effective_url = url or str(prev_lf.get("baseUrl") or "https://us.cloud.langfuse.com")
        effective_toolsets = norm_toolsets if mcp_toolsets is not None else normalize_mcp_toolsets(str(prev_lf.get("mcpToolsets") or ""))
        tel["langfuse"] = {
            "enabled": True,
            "baseUrl": effective_url,
            "mcpEnabled": enable_mcp,
            "docsMcpEnabled": enable_docs_mcp,
            "mcpToolsets": effective_toolsets,
        }
        if public_key:
            secrets_to_seal["langfuse_public_key"] = public_key
        if secret_key:
            secrets_to_seal["langfuse_secret_key"] = secret_key
    elif clean_sink == "posthog":
        tel["posthog"] = {"enabled": True, "host": url or "https://us.i.posthog.com"}
        if api_key:
            secrets_to_seal["posthog_api_key"] = api_key
    else:
        tel["otlp"] = {"enabled": True, "endpoint": url or ""}
        if api_key:
            secrets_to_seal["authorization"] = api_key

    doc["telemetry"] = tel
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")

    for existing_key in ("langfuse_public_key", "langfuse_secret_key", "posthog_api_key", "authorization"):
        if existing_key not in secrets_to_seal:
            prev = resolve_otel_secret(home, existing_key, env={})
            if prev:
                secrets_to_seal[existing_key] = prev
    status = register_otel_namespace(home, secrets=secrets_to_seal)

    mcp_wired_hosts: list[str] = []
    if clean_sink == "langfuse":
        target_mcp_hosts = [h for h in wire_mcp_hosts if h in SUPPORTED_LANGFUSE_MCP_HOSTS] if wire_mcp_hosts is not None else _detect_present_mcp_hosts(home)
        if target_mcp_hosts:
            lf_obj = tel["langfuse"]
            assert isinstance(lf_obj, dict)
            mcp_res = apply_host_langfuse_mcp(
                user_home=home,
                hosts=target_mcp_hosts,
                bridge_script=bridge_script or _default_bridge_script(home),
                enable_mcp=enable_mcp,
                enable_docs_mcp=enable_docs_mcp,
                toolsets=str(lf_obj.get("mcpToolsets") or ""),
            )
            raw_wh = mcp_res.get("wired_hosts")
            if isinstance(raw_wh, list):
                mcp_wired_hosts = [str(x) for x in raw_wh]

    return {
        "passed": True,
        "sink": clean_sink,
        "config_path": str(cfg_path),
        "provider": status.provider,
        "encrypted_keys": list(status.encrypted_keys),
        "mcp_wired_hosts": mcp_wired_hosts,
    }


def build_telemetry_viewmodel(
    *,
    user_home: Path,
    runtime_root: Path | None = None,
    repo_root: Path | None = None,
    include_backfill: bool = True,
) -> dict[str, object]:
    """Build Tab 4 Telemetry & Store Web Console view-model with strictly masked credentials."""
    home = user_home.resolve()
    cfg_path = home / ".nyssa-ai" / APPLICATION_NAME / "config.json"
    tel_cfg: dict[str, object] = {}
    if cfg_path.is_file():
        try:
            loaded: object = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict) and isinstance(loaded.get("telemetry"), dict):
                tel_cfg = {str(k): v for k, v in loaded["telemetry"].items()}
        except (OSError, json.JSONDecodeError):
            tel_cfg = {}

    enabled = tel_cfg.get("enabled") is True
    lf_pk = resolve_otel_secret(home, "langfuse_public_key", env={})
    lf_sk = resolve_otel_secret(home, "langfuse_secret_key", env={})
    ph_key = resolve_otel_secret(home, "posthog_api_key", env={})

    lf_sub = tel_cfg.get("langfuse") if isinstance(tel_cfg.get("langfuse"), dict) else {}
    ph_sub = tel_cfg.get("posthog") if isinstance(tel_cfg.get("posthog"), dict) else {}
    ot_sub = tel_cfg.get("otlp") if isinstance(tel_cfg.get("otlp"), dict) else {}
    assert isinstance(lf_sub, dict) and isinstance(ph_sub, dict) and isinstance(ot_sub, dict)

    sinks_view = [
        {
            "name": "Langfuse (Eval & Trace Store)",
            "id": "langfuse",
            "configured": bool(lf_pk and lf_sk),
            "url": str(lf_sub.get("baseUrl") or "https://us.cloud.langfuse.com"),
            "masked_auth": _mask_token(lf_pk) if (lf_pk and lf_sk) else "(not configured)",
        },
        {
            "name": "PostHog (App & User Paths)",
            "id": "posthog",
            "configured": bool(ph_key),
            "url": str(ph_sub.get("host") or "https://us.i.posthog.com"),
            "masked_auth": _mask_token(ph_key) if ph_key else "(not configured)",
        },
        {
            "name": "Custom OTLP/HTTP Collector",
            "id": "otlp",
            "configured": bool(ot_sub.get("endpoint")),
            "url": str(ot_sub.get("endpoint") or "(not configured)"),
            "masked_auth": "[SEALED]" if ot_sub.get("endpoint") else "(not configured)",
        },
    ]

    hooks_view = inspect_host_telemetry_hooks(user_home=home)
    mcp_view = inspect_host_langfuse_mcp(user_home=home)
    backfill_view: dict[str, object] = (
        discover_historical_transcripts(user_home=home, runtime_root=runtime_root, repo_root=repo_root)
        if include_backfill
        else {"skipped": True, "hint": "Run otel_traces.py discover for transcript counts"}
    )
    rules = load_capture_rules(home, repo_root=repo_root)
    installed_plugins = discover_installed_plugins(home, repo_root=repo_root)
    lf_companion = inspect_langfuse_skill_channels(user_home=home, repo_root=repo_root)
    return {
        "opt_in_enabled": enabled,
        "capture_rules": {
            "configured": rules.configured,
            "when": rules.when,
            "capture_detail": rules.capture_detail,
            "watch_plugins": list(rules.watch_plugins),
            "watch_skills": list(rules.watch_skills),
            "exclude_paths": list(rules.exclude_paths),
        },
        "installed_plugins": installed_plugins,
        "sinks": sinks_view,
        "langfuse_mcp": {
            "enabled": bool(lf_sub.get("mcpEnabled", True)),
            "docs_enabled": bool(lf_sub.get("docsMcpEnabled", True)),
            "toolsets": normalize_mcp_toolsets(str(lf_sub.get("mcpToolsets") or "")),
            "hosts": mcp_view["hosts"],
        },
        "companion_skills": {
            "langfuse": lf_companion,
        },
        "host_hooks": hooks_view["hosts"],
        "backfill": backfill_view,
    }


def render_telemetry_status_markdown(vm: Mapping[str, object]) -> str:
    """Render a compact <=100-col Markdown status summary for otel_traces.py status."""
    rules = vm.get("capture_rules") if isinstance(vm.get("capture_rules"), Mapping) else {}
    watch = ",".join(str(x) for x in (rules.get("watch_plugins") or [])) or "all"
    lines = [
        f"**Telemetry:** `{'ON' if vm.get('opt_in_enabled') else 'OFF'}` | **When:** `{rules.get('when', 'off')}` | **Detail:** `{rules.get('capture_detail', 'debug')}` | **Watch:** `{watch}`",
        "",
        "| Sink | State | Endpoint / Auth |",
        "| :--- | :---: | :--- |",
    ]
    sinks = vm.get("sinks")
    if isinstance(sinks, list):
        for s in sinks:
            if isinstance(s, Mapping):
                lines.append(f"| `{s.get('id', '')}` | `{'ON' if s.get('configured') else 'OFF'}` | `{s.get('url', '')}` ({s.get('masked_auth', '')}) |")
    lines.extend(["", "| Host | Langfuse MCP | Docs MCP | Telemetry Hook |", "| :--- | :---: | :---: | :---: |"])
    mcp_obj = vm.get("langfuse_mcp") if isinstance(vm.get("langfuse_mcp"), Mapping) else {}
    mcp_by_host = {str(r.get("host")): r for r in (mcp_obj.get("hosts") or []) if isinstance(r, Mapping)}
    hk_by_host = {str(r.get("host")): r for r in (vm.get("host_hooks") or []) if isinstance(r, Mapping)}
    for host in sorted(set(mcp_by_host) | set(hk_by_host)):
        m_row = mcp_by_host.get(host, {})
        h_row = hk_by_host.get(host, {})
        lines.append(
            f"| `{host}` | `{'ON' if m_row.get('langfuse_mcp') else '-'}` | "
            f"`{'ON' if m_row.get('docs_mcp') else '-'}` | `{'ON' if (h_row.get('wired') or h_row.get('installed')) else '-'}` |"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Delegate CLI invocation to telemetry.telemetry_cli.main."""
    from telemetry.telemetry_cli import main as cli_main

    return cli_main(argv)
