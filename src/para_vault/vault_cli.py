"""Responsibility: Subcommand CLI dispatcher for deterministic PARA inbox filing, 4-archives lifecycle, and MOC synchronization.
Public interface:
+-- WORKFLOW_COMMANDS
+-- register_workflow_subparsers(subparsers)
`-- run_workflow_subcommand(args)
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from para_vault.archive_manager import archive_item, reactivate_item
from para_vault.inbox_filer import file_inbox
from para_vault.moc_indexer import sync_mocs

WORKFLOW_COMMANDS = frozenset({"file-inbox", "archive", "reactivate", "sync-mocs"})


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
    arch_p.add_argument("--reason", default="Archived via para-vault CLI")
    arch_p.add_argument("--date", default=None)
    arch_p.add_argument("--allow-area-archive", action="store_true")
    arch_p.add_argument("--json", action="store_true")

    react_p = subparsers.add_parser("reactivate", help="Reactivate an item from 4-archives/ with dated body history.")
    react_p.add_argument("vault_root", type=Path)
    react_p.add_argument("archived_rel", help="Vault-relative path under 4-archives/.")
    react_p.add_argument("destination_rel", help="Active PARA destination path.")
    react_p.add_argument("--date", default=None)
    react_p.add_argument("--json", action="store_true")

    moc_p = subparsers.add_parser("sync-mocs", help="Create, refresh, split (L0/L1), and prune Area and Resource MOCs.")
    moc_p.add_argument("vault_root", type=Path)
    moc_p.add_argument("--split-threshold", type=int, default=15)
    moc_p.add_argument("--today", default=None)
    moc_p.add_argument("--allow-canonical-overwrite", action="store_true")
    moc_p.add_argument("--json", action="store_true")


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
