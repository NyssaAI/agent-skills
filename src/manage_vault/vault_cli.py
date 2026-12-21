"""Responsibility: Subcommand CLI dispatcher for vault validation, initialization, inbox filing, archiving, MOC sync, and case repair.
Public interface:
+-- WORKFLOW_COMMANDS
+-- register_workflow_subparsers(subparsers)
+-- run_validator_cli(argv)
`-- run_workflow_subcommand(args)
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from manage_vault.archive_manager import archive_item, reactivate_item
from manage_vault.case_fixer import fix_folder_casing
from manage_vault.inbox_filer import file_inbox
from manage_vault.moc_indexer import sync_mocs

WORKFLOW_COMMANDS = frozenset({"file-inbox", "archive", "reactivate", "sync-mocs", "fix-case"})


def register_workflow_subparsers(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register file-inbox, archive, reactivate, and sync-mocs subcommands."""
    inbox_p = subparsers.add_parser("file-inbox", help="Deterministically file resolved 0-inbox captures.")
    inbox_p.add_argument("vault_root", type=Path)
    inbox_p.add_argument("--route", action="append", default=[], help="Explicit FILENAME=DEST_REL mapping.")
    inbox_p.add_argument("--dry-run", action="store_true")
    inbox_p.add_argument("--json", action="store_true")

    arch_p = subparsers.add_parser("archive", help="Archive a Project folder, note, or Source Record into 4-archives/.")
    arch_p.add_argument("vault_root", type=Path)
    arch_p.add_argument("target_rel", help="Vault-relative path to archive.")
    arch_p.add_argument("--reason", default="Archived via manage-vault CLI")
    arch_p.add_argument("--date", default=None)
    arch_p.add_argument("--allow-area-archive", action="store_true")
    arch_p.add_argument("--json", action="store_true")

    react_p = subparsers.add_parser("reactivate", help="Reactivate an item from 4-archives/ with dated body history.")
    react_p.add_argument("vault_root", type=Path)
    react_p.add_argument("archived_rel", help="Vault-relative path under 4-archives/.")
    react_p.add_argument("destination_rel", help="Active PARA destination path.")
    react_p.add_argument("--date", default=None)
    react_p.add_argument("--json", action="store_true")

    moc_p = subparsers.add_parser("sync-mocs", help="Create, refresh, split (L0/L1), and prune vault MOCs.")
    moc_p.add_argument("vault_root", type=Path)
    moc_p.add_argument("--split-threshold", type=int, default=15)
    moc_p.add_argument("--today", default=None)
    moc_p.add_argument("--allow-canonical-overwrite", action="store_true")
    moc_p.add_argument("--json", action="store_true")

    case_p = subparsers.add_parser("fix-case", help="Preview or apply link-safe lowercase kebab-case folder renames.")
    case_p.add_argument("vault_root", type=Path)
    case_p.add_argument("--apply", action="store_true")
    case_p.add_argument("--json", action="store_true")


def run_workflow_subcommand(args: argparse.Namespace) -> int:
    """Execute one of the PARA workflow subcommands and print structured output."""
    cmd = str(args.command)
    if cmd == "file-inbox":
        route_map: dict[str, str] = {}
        for item in args.route:
            if "=" in item:
                k, v = item.split("=", 1)
                route_map[k.strip()] = v.strip()
        rep = file_inbox(args.vault_root, dry_run=bool(args.dry_run), routes=route_map)
        if args.json:
            print(json.dumps(asdict(rep), indent=2))
        else:
            print(f"[DONE] Filed {rep.filed_count} item(s); held {rep.held_count} item(s) in 0-inbox/.")
        return 0

    if cmd == "archive":
        res = archive_item(
            args.vault_root,
            args.target_rel,
            reason=args.reason,
            archived_date=args.date,
            allow_area_archive=bool(args.allow_area_archive),
        )
        if args.json:
            print(json.dumps(asdict(res), indent=2))
        else:
            tag = "PASS" if res.passed else "FAIL"
            print(f"[{tag}] {res.source} -> {res.destination} ({res.error or 'ok'})")
        return 0 if res.passed else 1

    if cmd == "reactivate":
        res = reactivate_item(
            args.vault_root,
            args.archived_rel,
            args.destination_rel,
            reactivated_date=args.date,
        )
        if args.json:
            print(json.dumps(asdict(res), indent=2))
        else:
            tag = "PASS" if res.passed else "FAIL"
            print(f"[{tag}] {res.source} -> {res.destination} ({res.error or 'ok'})")
        return 0 if res.passed else 1

    if cmd == "fix-case":
        rep_case = fix_folder_casing(args.vault_root, apply=bool(args.apply))
        if args.json:
            print(json.dumps(asdict(rep_case), indent=2))
        else:
            mode = "APPLIED" if rep_case.applied else "DRY-RUN"
            print(f"[{mode}] {len(rep_case.planned_renames)} folder(s) to rename; {rep_case.renamed_count} renamed.")
        return 0 if not rep_case.errors else 1

    moc_rep = sync_mocs(
        args.vault_root,
        today=args.today,
        split_threshold=int(args.split_threshold),
        allow_canonical_overwrite=bool(args.allow_canonical_overwrite),
    )
    if args.json:
        print(json.dumps(asdict(moc_rep), indent=2))
    else:
        print(
            f"[PASS] MOC sync: {len(moc_rep.created_mocs)} created, "
            f"{len(moc_rep.updated_mocs)} updated, {moc_rep.pruned_links} dead links pruned."
        )
    return 0


def run_validator_cli(argv: list[str] | None = None) -> int:
    """CLI entrypoint for validate, init, and vault workflow subcommands."""
    import sys
    from manage_vault.validator import init_vault, report_to_dict, validate_vault
    from manage_vault.vault_config import load_vault_config

    parser = argparse.ArgumentParser(description="Deterministic vault structure validator and scaffolder.")
    subparsers = parser.add_subparsers(dest="command")

    val_p = subparsers.add_parser("validate", help="Validate a vault_root.")
    val_p.add_argument("vault_root", type=Path, help="Path to the vault_root.")
    val_p.add_argument("--config", type=Path, default=None)
    val_p.add_argument("--repo-root", type=Path, default=None)
    val_p.add_argument("--user-home", type=Path, default=None)
    val_p.add_argument("--preset", choices=("para", "standard"), default=None)
    val_p.add_argument("--fail-on-warnings", action="store_true")
    val_p.add_argument("--check-frontmatter", action="store_true")
    val_p.add_argument("--check-links", action="store_true")
    val_p.add_argument("--migrate-dry-run", action="store_true")
    val_p.add_argument("--json", action="store_true")

    init_p = subparsers.add_parser("init", help="Idempotently initialize required vault directories.")
    init_p.add_argument("vault_root", type=Path)
    init_p.add_argument("--config", type=Path, default=None)
    init_p.add_argument("--repo-root", type=Path, default=None)
    init_p.add_argument("--user-home", type=Path, default=None)
    init_p.add_argument("--preset", choices=("para", "standard"), default=None)
    init_p.add_argument("--no-seed-indexes", action="store_true")
    init_p.add_argument("--json", action="store_true")
    register_workflow_subparsers(subparsers)

    all_commands = {"validate", "init", *WORKFLOW_COMMANDS}
    raw_args = list(sys.argv[1:] if argv is None else argv)
    if raw_args and raw_args[0] not in {*all_commands, "-h", "--help"}:
        raw_args = ["validate", *raw_args]

    args = parser.parse_args(raw_args)
    if args.command in WORKFLOW_COMMANDS:
        return run_workflow_subcommand(args)
    if args.command not in {"validate", "init"}:
        parser.print_help()
        return 1

    cfg, sources = load_vault_config(
        config_path=args.config, repo_root=args.repo_root, user_home=args.user_home
    )
    if args.command == "init":
        seed = False if args.no_seed_indexes else None
        report = init_vault(args.vault_root, config=cfg, config_sources=sources, seed_indexes=seed, preset=args.preset)
    else:
        report = validate_vault(
            args.vault_root,
            config=cfg,
            config_sources=sources,
            fail_on_warnings=args.fail_on_warnings,
            check_frontmatter=args.check_frontmatter,
            check_links=args.check_links,
            migrate_dry_run=args.migrate_dry_run,
            preset=args.preset,
        )

    if args.json:
        print(json.dumps(report_to_dict(report), indent=2))
    else:
        status = "PASS" if report.passed else "FAIL"
        print(
            f"[{status}] {report.vault_root} "
            f"({report.error_count} errors, {report.warning_count} warnings, {len(report.created_paths)} created)"
        )
        for finding in report.findings:
            print(f"  - [{finding.severity.upper()}] {finding.rule_id} ({finding.path}): {finding.message}")
    return 0 if report.passed else 1
