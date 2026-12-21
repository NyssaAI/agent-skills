#!/usr/bin/env python3
"""Responsibility: Bundled CLI entrypoint for schema-driven file-triage plan, explain, and apply commands.
Public interface:
`-- main(argv)
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

_HERE = Path(__file__).resolve()
for _idx in (3, 1):
    if len(_HERE.parents) > _idx:
        _src = _HERE.parents[_idx] / "src"
        if _src.is_dir():
            if str(_src) not in sys.path:
                sys.path.insert(0, str(_src))
            break

from file_triage.executor import apply_triage  # noqa: E402
from file_triage.planner import explain_file, plan_triage, render_plan_markdown  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Schema-driven file triage for Vault Scope.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan", help="Preview a dry-run triage plan for inbox or drop folder.")
    p_plan.add_argument("source_dir", nargs="?", type=Path, default=None)
    p_plan.add_argument("--vault-root", type=Path, required=True)
    p_plan.add_argument("--preset", choices=("para", "standard", "custom"), default=None)
    p_plan.add_argument("--copy", action="store_true", help="Copy external drop-folder files instead of moving.")
    p_plan.add_argument("--json", action="store_true", dest="as_json")
    p_plan.add_argument("--markdown", action="store_true")

    p_exp = sub.add_parser("explain", help="Explain routing signals for a single file.")
    p_exp.add_argument("file_path", type=Path)
    p_exp.add_argument("--vault-root", type=Path, required=True)
    p_exp.add_argument("--preset", choices=("para", "standard", "custom"), default=None)
    p_exp.add_argument("--copy", action="store_true")

    p_app = sub.add_parser("apply", help="Execute approved file triage (moves by default; --copy optional).")
    p_app.add_argument("source_dir", nargs="?", type=Path, default=None)
    p_app.add_argument("--vault-root", type=Path, required=True)
    p_app.add_argument("--preset", choices=("para", "standard", "custom"), default=None)
    p_app.add_argument("--copy", action="store_true")
    p_app.add_argument("--allow-new-folders", action="store_true")
    p_app.add_argument("--dry-run", action="store_true")
    p_app.add_argument("--json", action="store_true", dest="as_json")

    args = parser.parse_args(argv)
    if args.command == "plan":
        plan = plan_triage(args.source_dir, args.vault_root, copy_mode=args.copy, preset_override=args.preset)
        if args.as_json:
            print(json.dumps(asdict(plan), indent=2))
        else:
            print(render_plan_markdown(plan))
        return 0
    if args.command == "explain":
        out = explain_file(args.file_path, args.vault_root, copy_mode=args.copy, preset_override=args.preset)
        print(json.dumps(out, indent=2))
        return 0
    res = apply_triage(
        args.source_dir,
        args.vault_root,
        dry_run=args.dry_run,
        copy_mode=args.copy,
        allow_new_folders=args.allow_new_folders,
        preset_override=args.preset,
    )
    print(json.dumps(asdict(res), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
