"""Responsibility: APM view-model builder, CLI dispatcher, and Local Web Console launcher (apm.py).
Public interface:
+-- build_apm_viewmodel()
`-- main(argv)
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
from pathlib import Path
import sys

from package_manager.hook_projector import run_hooks_cli
from package_manager.host_merger import rollback_host_merge
from package_manager.machine_inventory import build_machine_inventory, render_machine_inventory_markdown
from package_manager.package_search import render_search_results_markdown, render_skills_list_markdown, search_packages_and_skills
from package_manager.publisher import pack_package, publish_to_catalog, scaffold_package
from package_manager.resolver import (
    install_package,
    list_packages,
    pin_package,
    remove_package,
    update_package,
    verify_packages,
)
from package_manager.skill_toggles import build_skills_viewmodel, set_skill_enabled
from setup_doctor.doctor_dashboard import (
    build_doctor_viewmodel,
    detect_project_root,
    render_doctor_markdown,
    repair_host_drift,
)
from setup_doctor.setup_wizard import (
    apply_setup_plan,
    build_chat_ui_snapshot,
    build_setup_plan,
    render_chat_ui_markdown,
    resolve_config_ui_preference,
)
from setup_doctor.web_server import run_web_console


def build_apm_viewmodel(
    *,
    user_home: Path,
    target_workspace: Path | None = None,
    catalog_path: Path | None = None,
    search_query: str = "",
) -> dict[str, object]:
    """Build the shared Tab 3 APM view-model consumed by the Web Console and --json CLI."""
    installed = list_packages(user_home=user_home, target_workspace=target_workspace)
    verify_res = verify_packages(user_home=user_home, target_workspace=target_workspace)
    if search_query.strip():
        q = search_query.strip().lower()
        installed = [p for p in installed if q in str(p.get("name", "")).lower()]

    catalog_latest: dict[str, str] = {}
    if catalog_path is not None and catalog_path.is_file():
        try:
            loaded: object = json.loads(catalog_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("packages"), dict):
                for k, v in loaded["packages"].items():
                    if isinstance(v, dict) and isinstance(v.get("latest"), str):
                        catalog_latest[str(k)] = str(v["latest"])
        except (OSError, json.JSONDecodeError):
            catalog_latest = {}

    for pkg in installed:
        latest = catalog_latest.get(str(pkg.get("name", "")))
        pkg["latest_available"] = latest
        pkg["update_available"] = bool(latest and latest != pkg.get("version"))

    return {
        "scope": "Project" if target_workspace is not None else "Global: user_home",
        "lock_healthy": bool(verify_res.get("passed", True)),
        "search_query": search_query,
        "packages": installed,
        "verification": verify_res,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for APM, Doctor, Setup Wizard, and the Local Web Console."""
    parser = argparse.ArgumentParser(description="NyssaAI Agent Package Manager (APM) and Local Web Console CLI.")
    sub = parser.add_subparsers(dest="command")

    default_proj = detect_project_root() or Path.cwd()
    for cmd_name in ("web", "chat", "tui", "list", "verify", "inspect"):
        p = sub.add_parser(cmd_name)
        p.add_argument("--user-home", type=Path, default=Path.home())
        p.add_argument("--repo-root", type=Path, default=default_proj)
        p.add_argument("--workspace", type=Path, default=None)
        p.add_argument("--catalog", type=Path, default=None)
        p.add_argument("--platform", default=None)
        p.add_argument("--web", action="store_true")
        p.add_argument("--chat", action="store_true")
        p.add_argument("--port", type=int, default=0)
        p.add_argument("--no-open", action="store_true")
        p.add_argument("--json", action="store_true")

    srch_p = sub.add_parser("search")
    srch_p.add_argument("query")
    srch_p.add_argument("--owner", default=None)
    srch_p.add_argument("--limit", type=int, default=10)
    srch_p.add_argument("--user-home", type=Path, default=Path.home())
    srch_p.add_argument("--json", action="store_true")

    inst_p = sub.add_parser("install")
    inst_p.add_argument("spec")
    inst_p.add_argument("--user-home", type=Path, default=Path.home())
    inst_p.add_argument("--workspace", type=Path, default=None)
    inst_p.add_argument("--vault-root", type=Path, default=None)
    inst_p.add_argument("--catalog", type=Path, default=None)
    inst_p.add_argument("--skill", dest="subskill", default=None, help="Install a single named skill from a multi-skill repo (e.g. langfuse).")
    inst_p.add_argument("--pin", action="store_true")
    inst_p.add_argument("--json", action="store_true")

    for name_cmd in ("update", "pin", "unpin", "remove"):
        np = sub.add_parser(name_cmd)
        np.add_argument("package_name")
        np.add_argument("--user-home", type=Path, default=Path.home())
        np.add_argument("--workspace", type=Path, default=None)
        np.add_argument("--catalog", type=Path, default=None)
        np.add_argument("--json", action="store_true")

    rb_p = sub.add_parser("rollback")
    rb_p.add_argument("--op-id", required=True)
    rb_p.add_argument("--user-home", type=Path, default=Path.home())
    rb_p.add_argument("--json", action="store_true")

    init_p = sub.add_parser("init")
    init_p.add_argument("target_dir", type=Path)
    init_p.add_argument("--name", required=True)
    init_p.add_argument("--version", default="0.1.0")
    init_p.add_argument("--json", action="store_true")

    pack_p = sub.add_parser("pack")
    pack_p.add_argument("package_dir", type=Path)
    pack_p.add_argument("--output-dir", type=Path, required=True)
    pack_p.add_argument("--json", action="store_true")

    pub_p = sub.add_parser("publish")
    pub_p.add_argument("package_dir", type=Path)
    pub_p.add_argument("--catalog", type=Path, required=True)
    pub_p.add_argument("--output-dir", type=Path, required=True)
    pub_p.add_argument("--json", action="store_true")

    doc_p = sub.add_parser("doctor")
    doc_p.add_argument("--repo-root", type=Path, default=default_proj)
    doc_p.add_argument("--user-home", type=Path, default=Path.home())
    doc_p.add_argument("--vault-root", type=Path, default=None)
    doc_p.add_argument("--repair", default=None)
    doc_p.add_argument("--platform", default=None)
    doc_p.add_argument("--web", action="store_true")
    doc_p.add_argument("--chat", action="store_true")
    doc_p.add_argument("--port", type=int, default=0)
    doc_p.add_argument("--no-open", action="store_true")
    doc_p.add_argument("--json", action="store_true")

    set_p = sub.add_parser("setup")
    set_p.add_argument("--repo-root", type=Path, default=default_proj)
    set_p.add_argument("--user-home", type=Path, default=Path.home())
    set_p.add_argument("--vault-root", type=Path, default=None)
    set_p.add_argument("--voice-scope", choices=("global", "project", "baseline"), default="global")
    set_p.add_argument("--install-scope", choices=("global", "project"), default="global")
    set_p.add_argument("--hosts", nargs="+", default=["antigravity", "claude-code", "codex", "cursor"])
    set_p.add_argument("--enable-telemetry", action="store_true")
    set_p.add_argument("--disable-telemetry", action="store_true")
    set_p.add_argument("--apply", action="store_true")
    set_p.add_argument("--platform", default=None)
    set_p.add_argument("--web", action="store_true")
    set_p.add_argument("--chat", action="store_true")
    set_p.add_argument("--port", type=int, default=0)
    set_p.add_argument("--no-open", action="store_true")
    set_p.add_argument("--json", action="store_true")

    sk_p = sub.add_parser("skills")
    sk_p.add_argument("action", nargs="?", choices=("list", "enable", "disable"), default="list")
    sk_p.add_argument("skill_name", nargs="?", default=None)
    sk_p.add_argument("--user-home", type=Path, default=Path.home())
    sk_p.add_argument("--repo-root", type=Path, default=default_proj)
    sk_p.add_argument("--json", action="store_true")

    hk_p = sub.add_parser("hooks")
    hk_p.add_argument("action", nargs="?", choices=("list", "enable", "disable", "diff", "apply", "rollback"), default="list")
    hk_p.add_argument("hook_id", nargs="?", default=None)
    hk_p.add_argument("--plugin", default=None)
    hk_p.add_argument("--hosts", nargs="+", default=None)
    hk_p.add_argument("--scope", choices=("global", "project"), default="global")
    hk_p.add_argument("--op-id", default=None)
    hk_p.add_argument("--user-home", type=Path, default=Path.home())
    hk_p.add_argument("--repo-root", type=Path, default=default_proj)
    hk_p.add_argument("--json", action="store_true")

    raw_argv = list(sys.argv[1:] if argv is None else argv)
    implicit_default = len(raw_argv) == 0
    args = parser.parse_args(raw_argv or ["tui"])
    cmd = str(args.command or "tui")
    ui_pref = resolve_config_ui_preference(platform_name=getattr(args, "platform", None))
    prefer_chat = bool(getattr(args, "chat", False)) or (
        bool(ui_pref.get("is_linux")) and not bool(getattr(args, "web", False)) and (cmd != "web" or implicit_default)
    )
    can_open_gui = not bool(getattr(args, "no_open", False)) and bool(ui_pref.get("has_gui_display", True))

    if cmd == "list":
        inv = build_machine_inventory(user_home=args.user_home, repo_root=args.repo_root, target_workspace=args.workspace)
        print(json.dumps(inv, indent=2) if args.json else render_machine_inventory_markdown(inv))
        return 0
    if cmd == "search":
        res = search_packages_and_skills(args.query, user_home=args.user_home, owner=args.owner, limit=int(args.limit))
        print(json.dumps(res, indent=2) if args.json else render_search_results_markdown(res))
        return 0
    if cmd == "verify":
        res = verify_packages(user_home=args.user_home, target_workspace=args.workspace)
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if cmd == "inspect":
        vm = build_apm_viewmodel(user_home=args.user_home, target_workspace=args.workspace, catalog_path=args.catalog)
        print(json.dumps(vm, indent=2))
        return 0
    if cmd == "hooks":
        return run_hooks_cli(args)
    if cmd == "skills":
        if args.action in {"enable", "disable"}:
            res = set_skill_enabled(user_home=args.user_home, skill_name=str(args.skill_name or ""), enabled=(args.action == "enable"), repo_root=args.repo_root)
            print(json.dumps(res, indent=2))
            return 0 if bool(res.get("passed")) else 1
        vm = build_skills_viewmodel(user_home=args.user_home, repo_root=args.repo_root)
        print(json.dumps(vm, indent=2) if args.json else render_skills_list_markdown(vm))
        return 0
    if cmd == "chat":
        snap = build_chat_ui_snapshot(user_home=args.user_home, repo_root=args.repo_root, platform_name=args.platform)
        print(json.dumps(snap, indent=2) if args.json else render_chat_ui_markdown(snap))
        return 0
    if cmd in {"web", "tui"}:
        if args.json:
            print(json.dumps(build_apm_viewmodel(user_home=args.user_home, target_workspace=args.workspace, catalog_path=args.catalog), indent=2))
            return 0
        if prefer_chat:
            snap = build_chat_ui_snapshot(user_home=args.user_home, repo_root=args.repo_root, platform_name=args.platform)
            print(render_chat_ui_markdown(snap))
            return 0
        return run_web_console(user_home=args.user_home, repo_root=args.repo_root, catalog_path=args.catalog, initial_tab="skills", port=int(args.port), open_browser=can_open_gui)
    if cmd == "install":
        res = install_package(args.spec, user_home=args.user_home, target_workspace=args.workspace, vault_root=args.vault_root, catalog_path=args.catalog, pin=bool(args.pin), subskill=args.subskill)
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if cmd == "update":
        res = update_package(args.package_name, user_home=args.user_home, target_workspace=args.workspace, catalog_path=args.catalog)
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if cmd in {"pin", "unpin"}:
        res = pin_package(args.package_name, user_home=args.user_home, target_workspace=args.workspace, pinned=(cmd == "pin"))
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if cmd == "remove":
        res = remove_package(args.package_name, user_home=args.user_home, target_workspace=args.workspace)
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if cmd == "rollback":
        res = rollback_host_merge(user_home=args.user_home, op_id=args.op_id)
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if cmd == "init":
        res = scaffold_package(args.target_dir, package_name=args.name, version=args.version)
        print(json.dumps(res, indent=2))
        return 0
    if cmd == "pack":
        res = pack_package(args.package_dir, output_dir=args.output_dir)
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if cmd == "publish":
        res = publish_to_catalog(args.package_dir, catalog_path=args.catalog, output_dir=args.output_dir)
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if cmd == "doctor":
        if args.repair:
            rep = repair_host_drift(repo_root=args.repo_root, user_home=args.user_home, host=(None if args.repair == "all" else str(args.repair)))
            print(json.dumps(rep, indent=2))
            return 0 if bool(rep.get("passed")) else 1
        if args.web:
            return run_web_console(user_home=args.user_home, repo_root=args.repo_root, vault_root=args.vault_root, initial_tab="doctor", port=int(args.port), open_browser=can_open_gui)
        if args.chat:
            snap = build_chat_ui_snapshot(user_home=args.user_home, repo_root=args.repo_root, vault_root=args.vault_root, platform_name=args.platform)
            print(json.dumps(snap, indent=2) if args.json else render_chat_ui_markdown(snap))
            return 0
        vm = build_doctor_viewmodel(repo_root=args.repo_root, user_home=args.user_home, vault_root=args.vault_root)
        print(json.dumps(vm, indent=2) if args.json else render_doctor_markdown(vm))
        return 0 if vm.get("overall_status") != "ERR" else 1

    tel_opt = True if bool(args.enable_telemetry) else (False if bool(args.disable_telemetry) else False)
    chosen_hosts = tuple(str(h) for h in args.hosts)
    if args.apply:
        res = apply_setup_plan(
            user_home=args.user_home,
            repo_root=args.repo_root,
            vault_root=args.vault_root,
            voice_scope=str(args.voice_scope),
            selected_hosts=chosen_hosts,
            install_scope=str(args.install_scope),
            telemetry_enabled=tel_opt,
        )
        print(json.dumps(res, indent=2))
        return 0 if bool(res.get("passed")) else 1
    if args.json:
        print(
            json.dumps(
                build_setup_plan(
                    user_home=args.user_home,
                    repo_root=args.repo_root,
                    vault_root=args.vault_root,
                    voice_scope=str(args.voice_scope),
                    selected_hosts=chosen_hosts,
                    install_scope=str(args.install_scope),
                    telemetry_enabled=tel_opt,
                ),
                indent=2,
            )
        )
        return 0
    if prefer_chat:
        snap = build_chat_ui_snapshot(user_home=args.user_home, repo_root=args.repo_root, vault_root=args.vault_root, platform_name=args.platform)
        print(render_chat_ui_markdown(snap))
        return 0
    return run_web_console(
        user_home=args.user_home,
        repo_root=args.repo_root,
        vault_root=args.vault_root,
        initial_tab="setup",
        port=int(args.port),
        open_browser=can_open_gui,
    )
