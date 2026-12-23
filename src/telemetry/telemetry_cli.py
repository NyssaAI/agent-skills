"""Responsibility: Command-line parser and subcommand dispatcher for skills/agent-telemetry/scripts/otel_traces.py.
Public interface:
`-- main(argv)
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path
import sys

from setup_doctor.doctor_dashboard import detect_project_root
from setup_doctor.setup_wizard import build_chat_ui_snapshot, render_chat_ui_markdown, resolve_config_ui_preference
from setup_doctor.web_server import run_web_console
from telemetry.capture_rules import VALID_CAPTURE_DETAIL, VALID_CAPTURE_WHEN, configure_capture_rules
from telemetry.host_hooks import (
    SUPPORTED_TELEMETRY_HOSTS,
    apply_host_telemetry_hooks,
    inspect_host_telemetry_hooks,
    preview_host_telemetry_hooks,
    rollback_host_telemetry_hooks,
)
from telemetry.host_mcp import (
    SUPPORTED_LANGFUSE_MCP_HOSTS,
    apply_host_langfuse_mcp,
    inspect_host_langfuse_mcp,
    preview_host_langfuse_mcp,
    rollback_host_langfuse_mcp,
)
from telemetry.langfuse_companion import install_or_sync_langfuse_skills, prune_duplicate_langfuse_projections
from telemetry.langfuse_mcp_bridge import run_sealed_langfuse_cli, serve_langfuse_mcp_stdio
from telemetry.telemetry_tui import (
    _default_bridge_script,
    build_telemetry_viewmodel,
    configure_telemetry_sink,
    render_telemetry_status_markdown,
)
from telemetry.transcript_backfill import (
    discover_historical_transcripts,
    export_historical_transcripts,
    validate_store_connectivity,
)


def _build_parser(default_proj: Path) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Multi-store telemetry setup, sealed Langfuse MCP broker, hooks, and backfill.")
    sub = parser.add_subparsers(dest="command")

    for simple_cmd in ("web", "chat", "tui", "status", "validate", "discover"):
        sp = sub.add_parser(simple_cmd)
        sp.add_argument("--user-home", type=Path, default=Path.home())
        sp.add_argument("--runtime-root", type=Path, default=None)
        sp.add_argument("--repo-root", type=Path, default=default_proj)
        sp.add_argument("--platform", default=None)
        sp.add_argument("--web", action="store_true")
        sp.add_argument("--chat", action="store_true")
        sp.add_argument("--port", type=int, default=0)
        sp.add_argument("--no-open", action="store_true")
        sp.add_argument("--json", action="store_true")

    mb_p = sub.add_parser("mcp-bridge")
    mb_p.add_argument("--user-home", type=Path, default=Path.home())
    mb_p.add_argument("--repo-root", type=Path, default=default_proj)
    mb_p.add_argument("--toolsets", default=None)

    lc_p = sub.add_parser("langfuse-cli")
    lc_p.add_argument("--user-home", type=Path, default=Path.home())
    lc_p.add_argument("--repo-root", type=Path, default=default_proj)
    lc_p.add_argument("cli_args", nargs=argparse.REMAINDER)

    mcp_p = sub.add_parser("mcp")
    mcp_p.add_argument("action", choices=("inspect", "diff", "apply", "rollback"))
    mcp_p.add_argument("--user-home", type=Path, default=Path.home())
    mcp_p.add_argument("--hosts", nargs="+", default=list(SUPPORTED_LANGFUSE_MCP_HOSTS))
    mcp_p.add_argument("--no-mcp", action="store_true")
    mcp_p.add_argument("--no-docs-mcp", action="store_true")
    mcp_p.add_argument("--toolsets", default=None)
    mcp_p.add_argument("--op-id", default=None)
    mcp_p.add_argument("--json", action="store_true")

    for sk_cmd in ("install-skills", "dedupe-skills"):
        sk_p = sub.add_parser(sk_cmd)
        sk_p.add_argument("--user-home", type=Path, default=Path.home())
        sk_p.add_argument("--repo-root", type=Path, default=default_proj)
        sk_p.add_argument("--hosts", nargs="+", default=["antigravity", "claude-code", "codex", "cursor"])
        sk_p.add_argument("--json", action="store_true")

    cfg_p = sub.add_parser("configure-sink")
    cfg_p.add_argument("--sink", choices=("langfuse", "posthog", "otlp"), required=True)
    cfg_p.add_argument("--url", default=None)
    cfg_p.add_argument("--public-key", default=None)
    cfg_p.add_argument("--secret-key", default=None)
    cfg_p.add_argument("--api-key", default=None)
    cfg_p.add_argument("--env-block", default=None)
    cfg_p.add_argument("--from-stdin", action="store_true")
    cfg_p.add_argument("--no-mcp", action="store_true")
    cfg_p.add_argument("--no-docs-mcp", action="store_true")
    cfg_p.add_argument("--mcp-toolsets", default=None)
    cfg_p.add_argument("--wire-mcp-hosts", nargs="*", default=None)
    cfg_p.add_argument("--user-home", type=Path, default=Path.home())
    cfg_p.add_argument("--json", action="store_true")

    rules_p = sub.add_parser("configure-rules")
    rules_p.add_argument("--when", choices=VALID_CAPTURE_WHEN, default="plugin-used")
    rules_p.add_argument("--capture-detail", choices=VALID_CAPTURE_DETAIL, default="debug")
    rules_p.add_argument("--watch-plugins", nargs="*", default=())
    rules_p.add_argument("--watch-skills", nargs="*", default=())
    rules_p.add_argument("--exclude-paths", nargs="*", default=())
    rules_p.add_argument("--scope", choices=("global", "project"), default="global")
    rules_p.add_argument("--user-home", type=Path, default=Path.home())
    rules_p.add_argument("--repo-root", type=Path, default=default_proj)
    rules_p.add_argument("--json", action="store_true")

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
    exp_p.add_argument("--matching-only", action="store_true")
    exp_p.add_argument("--all-transcripts", action="store_true")
    exp_p.add_argument("--sample", type=int, default=None)
    exp_p.add_argument("--skip-active-session", default=None)
    exp_p.add_argument("--dry-run", action="store_true")
    exp_p.add_argument("--json", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for agent-telemetry skill (otel_traces.py)."""
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    implicit_default = len(raw_argv) == 0
    default_proj = detect_project_root() or Path.cwd()
    parser = _build_parser(default_proj)
    args = parser.parse_args(raw_argv or ["tui"])
    cmd = str(args.command or "tui")

    if cmd == "mcp-bridge":
        return serve_langfuse_mcp_stdio(user_home=args.user_home, repo_root=args.repo_root, toolsets=args.toolsets)
    if cmd == "langfuse-cli":
        return run_sealed_langfuse_cli(args.cli_args, user_home=args.user_home, repo_root=args.repo_root)
    if cmd == "chat":
        snap = build_chat_ui_snapshot(user_home=args.user_home, repo_root=args.repo_root, runtime_root=args.runtime_root, platform_name=args.platform)
        print(json.dumps(snap, indent=2) if args.json else render_chat_ui_markdown(snap))
        return 0
    if cmd in {"web", "tui"}:
        if args.json:
            print(json.dumps(build_telemetry_viewmodel(user_home=args.user_home, runtime_root=args.runtime_root, repo_root=args.repo_root), indent=2))
            return 0
        ui_pref = resolve_config_ui_preference(platform_name=getattr(args, "platform", None))
        if bool(args.chat) or (bool(ui_pref.get("is_linux")) and not bool(args.web) and (cmd != "web" or implicit_default)):
            snap = build_chat_ui_snapshot(user_home=args.user_home, repo_root=args.repo_root, runtime_root=args.runtime_root, platform_name=args.platform)
            print(render_chat_ui_markdown(snap))
            return 0
        return run_web_console(
            user_home=args.user_home,
            repo_root=args.repo_root,
            runtime_root=args.runtime_root,
            initial_tab="telemetry",
            port=int(args.port),
            open_browser=not bool(args.no_open) and bool(ui_pref.get("has_gui_display", True)),
        )
    if cmd == "status":
        vm = build_telemetry_viewmodel(user_home=args.user_home, runtime_root=args.runtime_root, repo_root=args.repo_root, include_backfill=False)
        print(json.dumps(vm, indent=2) if args.json else render_telemetry_status_markdown(vm))
        return 0
    if cmd == "validate":
        res = validate_store_connectivity(user_home=args.user_home, repo_root=args.repo_root)
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if cmd == "discover":
        print(json.dumps(discover_historical_transcripts(user_home=args.user_home, runtime_root=args.runtime_root, repo_root=args.repo_root), indent=2))
        return 0
    if cmd == "install-skills":
        res = install_or_sync_langfuse_skills(user_home=args.user_home, repo_root=args.repo_root, hosts=list(args.hosts))
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if cmd == "dedupe-skills":
        res = prune_duplicate_langfuse_projections(user_home=args.user_home, repo_root=args.repo_root)
        print(json.dumps(res, indent=2))
        return 0
    if cmd == "mcp":
        b_script = _default_bridge_script(args.user_home)
        t_hosts = [str(h) for h in args.hosts]
        if args.action == "inspect":
            res = inspect_host_langfuse_mcp(user_home=args.user_home)
        elif args.action == "diff":
            res = preview_host_langfuse_mcp(
                user_home=args.user_home,
                hosts=t_hosts,
                bridge_script=b_script,
                enable_mcp=not bool(args.no_mcp),
                enable_docs_mcp=not bool(args.no_docs_mcp),
                toolsets=args.toolsets,
            )
        elif args.action == "apply":
            res = apply_host_langfuse_mcp(
                user_home=args.user_home,
                hosts=t_hosts,
                bridge_script=b_script,
                enable_mcp=not bool(args.no_mcp),
                enable_docs_mcp=not bool(args.no_docs_mcp),
                toolsets=args.toolsets,
            )
        else:
            res = rollback_host_langfuse_mcp(user_home=args.user_home, op_id=str(args.op_id or ""))
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed", True)) else 1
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
            enable_mcp=not bool(args.no_mcp),
            enable_docs_mcp=not bool(args.no_docs_mcp),
            mcp_toolsets=args.mcp_toolsets,
            wire_mcp_hosts=args.wire_mcp_hosts,
        )
        print(json.dumps(res, indent=2))
        return 0
    if cmd == "configure-rules":
        scope_target = args.repo_root if args.scope == "project" else args.user_home
        res = configure_capture_rules(
            user_home=args.user_home,
            when=args.when,
            watch_plugins=list(args.watch_plugins),
            watch_skills=list(args.watch_skills),
            exclude_paths=list(args.exclude_paths),
            capture_detail=args.capture_detail,
            target_scope_root=scope_target,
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

    match_flag: bool | None = True if bool(args.matching_only) else (False if bool(args.all_transcripts) else None)
    res = export_historical_transcripts(
        user_home=args.user_home,
        runtime_root=args.runtime_root,
        repo_root=args.repo_root,
        dry_run=bool(args.dry_run),
        only_matching=match_flag,
        sample_limit=args.sample,
        skip_active_session_id=args.skip_active_session,
    )
    print(json.dumps(res, indent=2))
    return 0 if bool(res.get("passed")) else 1
