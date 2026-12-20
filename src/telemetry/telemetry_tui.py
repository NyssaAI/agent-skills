"""Responsibility: Multi-store telemetry view-model builder, sink configurator, Local Web Console launcher, and CLI (otel_traces.py).
Public interface:
+-- build_telemetry_viewmodel()
+-- configure_telemetry_sink()
+-- main(argv)
`-- parse_telemetry_env_block(raw_text)
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path
import re
import sys

from package_manager.lockfile import load_lockfile
from setup_doctor.doctor_dashboard import detect_project_root
from setup_doctor.web_server import run_web_console
from telemetry.host_hooks import SUPPORTED_TELEMETRY_HOSTS, apply_host_telemetry_hooks, inspect_host_telemetry_hooks, preview_host_telemetry_hooks, rollback_host_telemetry_hooks
from telemetry.otel_config import APPLICATION_NAME, register_otel_namespace, resolve_otel_secret
from telemetry.transcript_backfill import discover_historical_transcripts, export_historical_transcripts, validate_store_connectivity


_ENV_LINE_RE = re.compile(r"^\s*(?:export\s+|\$env:)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+?)\s*$")
_STANDALONE_LF_SK_RE = re.compile(r"\b(sk-lf-[A-Za-z0-9-]{16,})\b")
_MASK_MARKERS: tuple[str, ...] = ("\u2022", "***", "...", "\u2026")


def _is_masked_value(val: str) -> bool:
    return any(marker in val for marker in _MASK_MARKERS)


def parse_telemetry_env_block(raw_text: str) -> dict[str, str]:
    """Extract Langfuse, PostHog, or OTLP settings from a pasted .env snippet or Langfuse key modal."""
    kv: dict[str, str] = {}
    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = _ENV_LINE_RE.match(stripped)
        if not m:
            continue
        key, raw_val = m.group(1).upper(), m.group(2).strip()
        if len(raw_val) >= 2 and raw_val[0] == raw_val[-1] and raw_val[0] in {'"', "'"}:
            raw_val = raw_val[1:-1].strip()
        if raw_val and not _is_masked_value(raw_val):
            kv[key] = raw_val

    out: dict[str, str] = {}
    if any(k in kv for k in ("LANGFUSE_SECRET_KEY", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_BASE_URL", "LANGFUSE_HOST")):
        out["sink"] = "langfuse"
        if kv.get("LANGFUSE_BASE_URL") or kv.get("LANGFUSE_HOST"):
            out["url"] = kv.get("LANGFUSE_BASE_URL") or kv["LANGFUSE_HOST"]
        if kv.get("LANGFUSE_PUBLIC_KEY"):
            out["public_key"] = kv["LANGFUSE_PUBLIC_KEY"]
        if kv.get("LANGFUSE_SECRET_KEY"):
            out["secret_key"] = kv["LANGFUSE_SECRET_KEY"]

    if "secret_key" not in out:
        m_sk = _STANDALONE_LF_SK_RE.search(raw_text)
        if m_sk and not _is_masked_value(m_sk.group(1)):
            out.setdefault("sink", "langfuse")
            out["secret_key"] = m_sk.group(1)

    if any(k in kv for k in ("POSTHOG_API_KEY", "NEXT_PUBLIC_POSTHOG_KEY", "POSTHOG_HOST", "NEXT_PUBLIC_POSTHOG_HOST")):
        out.setdefault("sink", "posthog")
        if kv.get("POSTHOG_HOST") or kv.get("NEXT_PUBLIC_POSTHOG_HOST"):
            out.setdefault("url", kv.get("POSTHOG_HOST") or kv["NEXT_PUBLIC_POSTHOG_HOST"])
        if kv.get("POSTHOG_API_KEY") or kv.get("NEXT_PUBLIC_POSTHOG_KEY"):
            out["api_key"] = kv.get("POSTHOG_API_KEY") or kv["NEXT_PUBLIC_POSTHOG_KEY"]

    if "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT" in kv:
        out.setdefault("sink", "otlp")
        out.setdefault("url", kv["OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"])
    return out


def _mask_token(secret: str | None) -> str:
    if not secret:
        return "(not set)"
    clean = secret.strip()
    if len(clean) <= 8:
        return "[SEALED ***]"
    return f"[SEALED {clean[:6]}..{clean[-2:]}]"


def configure_telemetry_sink(
    *,
    user_home: Path,
    sink: str,
    url: str | None = None,
    public_key: str | None = None,
    secret_key: str | None = None,
    api_key: str | None = None,
    env_block: str | None = None,
) -> dict[str, object]:
    """Enable telemetry in Global config.json and seal sink credentials in otel.json."""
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
    if clean_sink == "langfuse":
        tel["langfuse"] = {"enabled": True, "baseUrl": url or "https://us.cloud.langfuse.com"}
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
    return {
        "passed": True,
        "sink": clean_sink,
        "config_path": str(cfg_path),
        "provider": status.provider,
        "encrypted_keys": list(status.encrypted_keys),
    }


def build_telemetry_viewmodel(
    *,
    user_home: Path,
    runtime_root: Path | None = None,
    repo_root: Path | None = None,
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
    backfill_view = discover_historical_transcripts(user_home=home, runtime_root=runtime_root, repo_root=repo_root)
    locks = load_lockfile(home)
    lf_skill_installed = "langfuse" in locks or any(
        (home / rel / "skills" / "langfuse" / "SKILL.md").is_file()
        for rel in (".gemini/config/plugins/langfuse", ".claude/plugins/langfuse", ".codex/plugins/langfuse", ".cursor/plugins/langfuse")
    )
    return {
        "opt_in_enabled": enabled,
        "sinks": sinks_view,
        "companion_skills": {
            "langfuse": {
                "installed": lf_skill_installed,
                "package": "langfuse",
                "source": "github:langfuse/skills#skill=langfuse",
                "npx_command": 'npx skills add langfuse/skills --skill "langfuse"',
            }
        },
        "host_hooks": hooks_view["hosts"],
        "backfill": backfill_view,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for agent-telemetry skill (otel_traces.py)."""
    parser = argparse.ArgumentParser(description="Multi-store telemetry setup, Local Web Console, host hooks, and transcript backfill.")
    sub = parser.add_subparsers(dest="command")

    default_proj = detect_project_root() or Path.cwd()
    for simple_cmd in ("web", "tui", "status", "validate", "discover"):
        sp = sub.add_parser(simple_cmd)
        sp.add_argument("--user-home", type=Path, default=Path.home())
        sp.add_argument("--runtime-root", type=Path, default=None)
        sp.add_argument("--repo-root", type=Path, default=default_proj)
        sp.add_argument("--port", type=int, default=0)
        sp.add_argument("--no-open", action="store_true")
        sp.add_argument("--json", action="store_true")

    cfg_p = sub.add_parser("configure-sink")
    cfg_p.add_argument("--sink", choices=("langfuse", "posthog", "otlp"), required=True)
    cfg_p.add_argument("--url", default=None)
    cfg_p.add_argument("--public-key", default=None)
    cfg_p.add_argument("--secret-key", default=None)
    cfg_p.add_argument("--api-key", default=None)
    cfg_p.add_argument("--env-block", default=None, help="Paste multi-line LANGFUSE_* / POSTHOG_* .env snippet.")
    cfg_p.add_argument("--from-stdin", action="store_true", help="Read pasted .env snippet from stdin.")
    cfg_p.add_argument("--user-home", type=Path, default=Path.home())
    cfg_p.add_argument("--json", action="store_true")

    hk_p = sub.add_parser("hooks")
    hk_p.add_argument("action", choices=("inspect", "diff", "apply", "rollback"))
    hk_p.add_argument("--user-home", type=Path, default=Path.home())
    hk_p.add_argument("--hosts", nargs="+", default=list(SUPPORTED_TELEMETRY_HOSTS))
    hk_p.add_argument("--exporter", type=Path, default=Path(__file__).resolve().parents[2] / "hooks" / "otel-turn-exporter.py")
    hk_p.add_argument("--op-id", default=None)
    hk_p.add_argument("--json", action="store_true")

    exp_p = sub.add_parser("export")
    exp_p.add_argument("--user-home", type=Path, default=Path.home())
    exp_p.add_argument("--runtime-root", type=Path, default=None)
    exp_p.add_argument("--repo-root", type=Path, default=None)
    exp_p.add_argument("--dry-run", action="store_true")
    exp_p.add_argument("--json", action="store_true")

    raw_argv = list(sys.argv[1:] if argv is None else argv) or ["web"]
    args = parser.parse_args(raw_argv)
    cmd = str(args.command or "web")

    if cmd in {"web", "tui"}:
        if args.json:
            print(json.dumps(build_telemetry_viewmodel(user_home=args.user_home, runtime_root=args.runtime_root, repo_root=args.repo_root), indent=2))
            return 0
        return run_web_console(
            user_home=args.user_home,
            repo_root=args.repo_root,
            runtime_root=args.runtime_root,
            initial_tab="telemetry",
            port=int(args.port),
            open_browser=not bool(args.no_open),
        )
    if cmd == "status":
        print(json.dumps(build_telemetry_viewmodel(user_home=args.user_home, runtime_root=args.runtime_root, repo_root=args.repo_root), indent=2))
        return 0
    if cmd == "validate":
        res = validate_store_connectivity(user_home=args.user_home, repo_root=args.repo_root)
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if cmd == "discover":
        res = discover_historical_transcripts(user_home=args.user_home, runtime_root=args.runtime_root, repo_root=args.repo_root)
        print(json.dumps(res, indent=2))
        return 0
    if cmd == "configure-sink":
        stdin_block = sys.stdin.read() if bool(args.from_stdin) else None
        res = configure_telemetry_sink(
            user_home=args.user_home,
            sink=args.sink,
            url=args.url,
            public_key=args.public_key,
            secret_key=args.secret_key,
            api_key=args.api_key,
            env_block=args.env_block or stdin_block,
        )
        print(json.dumps(res, indent=2))
        return 0
    if cmd == "hooks":
        target_hosts = [str(h) for h in args.hosts]
        if args.action == "inspect":
            res = inspect_host_telemetry_hooks(user_home=args.user_home)
        elif args.action == "diff":
            res = preview_host_telemetry_hooks(user_home=args.user_home, hosts=target_hosts, exporter_script=args.exporter)
        elif args.action == "apply":
            res = apply_host_telemetry_hooks(user_home=args.user_home, hosts=target_hosts, exporter_script=args.exporter)
        else:
            res = rollback_host_telemetry_hooks(user_home=args.user_home, op_id=str(args.op_id or ""))
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed", True)) else 1

    res = export_historical_transcripts(
        user_home=args.user_home,
        runtime_root=args.runtime_root,
        repo_root=args.repo_root,
        dry_run=bool(args.dry_run),
    )
    print(json.dumps(res, indent=2))
    return 0 if bool(res.get("passed")) else 1
