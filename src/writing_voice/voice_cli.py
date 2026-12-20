"""Responsibility: CLI dispatcher for writing_voice linting, profile resolution, privacy-guarded scaffolding, and edit-diff learning.
Public interface:
`-- run_voice_cli(argv)
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import asdict
import json
from pathlib import Path
import sys

from writing_voice.config import load_lint_config, resolve_profile_bundle
from writing_voice.edit_diff import extract_rules_from_edit_diff
from writing_voice.lint_report import LintReport
from writing_voice.profile_manager import (
    check_repository_privacy,
    scaffold_voice_profile,
    validate_voice_profile,
)

_SUBCOMMANDS = {
    "lint",
    "resolve-profile",
    "init-profile",
    "validate-profile",
    "check-privacy",
    "diff-edits",
    "-h",
    "--help",
}


def run_voice_cli(
    argv: list[str] | None,
    *,
    lint_fn: Callable[..., LintReport],
    report_serializer: Callable[[LintReport], dict[str, object]],
) -> int:
    """Parse and execute writing_voice CLI commands."""
    parser = argparse.ArgumentParser(description="Deterministic writing-voice style checker and profile manager.")
    subparsers = parser.add_subparsers(dest="command")

    lint_p = subparsers.add_parser("lint", help="Lint one or more files (or '-' for stdin).")
    lint_p.add_argument("targets", nargs="+", help="File paths to lint, or '-' for stdin.")
    lint_p.add_argument("--config", type=Path, default=None)
    lint_p.add_argument("--repo-root", type=Path, default=None)
    lint_p.add_argument("--user-home", type=Path, default=None)
    lint_p.add_argument("--fail-on-warnings", action="store_true")
    lint_p.add_argument("--json", action="store_true")

    res_p = subparsers.add_parser("resolve-profile", help="Resolve active Writing Voice Profile bundle.")
    res_p.add_argument("--explicit", type=Path, default=None)
    res_p.add_argument("--repo-root", type=Path, default=None)
    res_p.add_argument("--user-home", type=Path, default=None)
    res_p.add_argument("--json", action="store_true")

    init_p = subparsers.add_parser("init-profile", help="Scaffold a scoped Writing Voice Profile.")
    init_p.add_argument("--scope", choices=("user_home", "repo_root"), default="user_home")
    init_p.add_argument("--repo-root", type=Path, default=None)
    init_p.add_argument("--user-home", type=Path, default=None)
    init_p.add_argument("--shared-repo-profile", action="store_true")
    init_p.add_argument("--overwrite", action="store_true")
    init_p.add_argument("--json", action="store_true")

    val_p = subparsers.add_parser("validate-profile", help="Validate VOICE.md structural headings.")
    val_p.add_argument("profile_dir", type=Path)
    val_p.add_argument("--json", action="store_true")

    priv_p = subparsers.add_parser("check-privacy", help="Verify .gitignore exclusions for repo_root profile.")
    priv_p.add_argument("--repo-root", type=Path, default=Path.cwd())
    priv_p.add_argument("--json", action="store_true")

    diff_p = subparsers.add_parser("diff-edits", help="Extract candidate style rules from draft vs edited prose.")
    diff_p.add_argument("original_file", type=Path)
    diff_p.add_argument("edited_file", type=Path)
    diff_p.add_argument("--scratch-root", type=Path, default=None)
    diff_p.add_argument("--json", action="store_true")

    raw_args = list(sys.argv[1:] if argv is None else argv)
    if raw_args and raw_args[0] not in _SUBCOMMANDS:
        raw_args = ["lint", *raw_args]

    args = parser.parse_args(raw_args)

    if args.command == "resolve-profile":
        home = args.user_home if args.user_home is not None else Path.home()
        resolved = resolve_profile_bundle(explicit_profile=args.explicit, repo_root=args.repo_root, user_home=home)
        if args.json:
            print(json.dumps(resolved, indent=2))
        else:
            print(f"Scope: {resolved['scope']} (default_fallback={resolved['is_default_fallback']})\nBundle: {resolved['bundle_dir']}")
        return 0 if bool(resolved.get("valid")) else 1

    if args.command == "init-profile":
        rep_init = scaffold_voice_profile(
            scope=args.scope,
            user_home=args.user_home or Path.home(),
            repo_root=args.repo_root or Path.cwd(),
            shared_repo_profile=args.shared_repo_profile,
            overwrite=args.overwrite,
        )
        print(json.dumps(asdict(rep_init), indent=2))
        return 0 if rep_init.passed else 1

    if args.command == "validate-profile":
        rep_val = validate_voice_profile(args.profile_dir)
        print(json.dumps(asdict(rep_val), indent=2))
        return 0 if rep_val.passed else 1

    if args.command == "check-privacy":
        guarded, msg = check_repository_privacy(args.repo_root)
        print(json.dumps({"privacy_guarded": guarded, "message": msg}, indent=2))
        return 0 if guarded else 1

    if args.command == "diff-edits":
        orig = args.original_file.read_text(encoding="utf-8")
        edit = args.edited_file.read_text(encoding="utf-8")
        diff_rep = extract_rules_from_edit_diff(orig, edit, scratch_root=args.scratch_root)
        out_dict = {
            "candidates": [asdict(c) for c in diff_rep.candidates],
            "ignored_factual_edits": diff_rep.ignored_factual_edits,
            "staged_preview_path": diff_rep.staged_preview_path,
        }
        print(json.dumps(out_dict, indent=2))
        return 0

    if args.command == "lint":
        cfg, sources = load_lint_config(config_path=args.config, repo_root=args.repo_root, user_home=args.user_home)
        results: dict[str, dict[str, object]] = {}
        overall_passed = True
        total_errors = 0
        total_warnings = 0

        for target in args.targets:
            text = sys.stdin.read() if target == "-" else Path(target).read_text(encoding="utf-8")
            label = "<stdin>" if target == "-" else str(Path(target))
            rep = lint_fn(text, cfg, config_sources=sources, fail_on_warnings=args.fail_on_warnings)
            results[label] = report_serializer(rep)
            total_errors += rep.error_count
            total_warnings += rep.warning_count
            overall_passed = overall_passed and rep.passed

        if args.json:
            payload: dict[str, object] = (
                next(iter(results.values()))
                if len(results) == 1
                else {"passed": overall_passed, "error_count": total_errors, "warning_count": total_warnings, "config_sources": sources, "files": results}
            )
            print(json.dumps(payload, indent=2))
        else:
            for label, rep_dict in results.items():
                print(f"[{'PASS' if rep_dict['passed'] else 'FAIL'}] {label} ({rep_dict['error_count']} errors, {rep_dict['warning_count']} warnings)")
        return 0 if overall_passed else 1

    parser.print_help()
    return 1
