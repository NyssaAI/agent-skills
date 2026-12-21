"""Responsibility: CLI entrypoint dispatching preflight, prepare, adversarial, grade, and run Waza subcommands.
Public interface:
`-- main(argv)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from eval_harness.waza_cli_exec import run_adversarial_cli_multi_model, run_waza_cli_multi_model
from eval_harness.waza_config import (
    HOST_AGENT_EXECUTORS,
    ROOT,
    SUPPORTED_EXECUTORS,
    _normalize_skill_name,
    resolve_plugin_root,
    resolve_waza_config,
)
from eval_harness.waza_host_grader import grade_host_run
from eval_harness.waza_preflight import preflight
from eval_harness.waza_prepare import prepare_adversarial_host_run, prepare_host_run

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    pf_p = sub.add_parser("preflight", help="Run $0 offline validation, Waza preflight, token checks, and mock triggers")
    pf_p.add_argument("--repo-root", type=Path, default=ROOT)
    pf_p.add_argument("--skill", type=str, default=None)
    pf_p.add_argument("--require-waza-cli", action="store_true")

    prep_p = sub.add_parser("prepare", help="Prepare isolated candidate workspaces for Antigravity or host-agent models")
    prep_p.add_argument("--repo-root", type=Path, default=ROOT)
    prep_p.add_argument("--skill", type=str, required=True)
    prep_p.add_argument("--suite", choices=("eval", "behavior"), default="behavior")
    prep_p.add_argument("--executor", type=str, default=None)
    prep_p.add_argument("--model", action="append", dest="models", default=None)
    prep_p.add_argument("--run-id", type=str, default=None)
    prep_p.add_argument("--output-dir", type=Path, default=None, help="External directory outside repo_root for candidate workspaces")

    grade_p = sub.add_parser("grade", help="Deterministically grade a completed host-agent run into a Waza 1.9 receipt")
    grade_p.add_argument("--repo-root", type=Path, default=ROOT)
    grade_p.add_argument("--run-dir", type=Path, required=True)

    run_p = sub.add_parser("run", help="Run Waza suite across 1..N models (isolated Waza CLI or host-agent prepare)")
    run_p.add_argument("--repo-root", type=Path, default=ROOT)
    run_p.add_argument("--skill", type=str, required=True)
    run_p.add_argument("--suite", choices=("eval", "behavior"), default="behavior")
    run_p.add_argument("--executor", type=str, default=None)
    run_p.add_argument("--model", action="append", dest="models", default=None)
    run_p.add_argument("--judge-model", type=str, default=None)
    run_p.add_argument("--run-id", type=str, default=None)
    run_p.add_argument("--output-dir", type=Path, default=None, help="External directory outside repo_root when executor is a host agent")

    adv_p = sub.add_parser(
        "adversarial",
        help="Run or prepare Waza built-in adversarial security packs (prompt-injection, scope-bypass) across 1..N models",
    )
    adv_p.add_argument("--repo-root", type=Path, default=ROOT)
    adv_p.add_argument("--skill", type=str, required=True)
    adv_p.add_argument("--packs", type=str, default="prompt-injection,scope-bypass")
    adv_p.add_argument("--executor", type=str, default=None)
    adv_p.add_argument("--model", action="append", dest="models", default=None)
    adv_p.add_argument("--run-id", type=str, default=None)
    adv_p.add_argument("--output-dir", type=Path, default=None, help="External directory outside repo_root when executor is a host agent")

    args = parser.parse_args(argv)
    args.repo_root = resolve_plugin_root(args.repo_root)
    if hasattr(args, "skill") and args.skill is not None:
        args.skill = _normalize_skill_name(args.skill)
    if args.command == "preflight":
        out = preflight(args.repo_root, skill=args.skill, require_waza_cli=args.require_waza_cli)
        print(json.dumps(out, indent=2))
        return 0 if out["passed"] else 1

    if args.command == "grade":
        out = grade_host_run(args.repo_root, args.run_dir)
        print(json.dumps(out, indent=2))
        return 0 if out["failed"] == 0 else 1

    plugin_id = "plugin-builder"
    if (args.repo_root / "plugin.json").is_file():
        plugin_id = json.loads((args.repo_root / "plugin.json").read_text(encoding="utf-8")).get("name", plugin_id)
    resolved_cfg = resolve_waza_config(
        args.repo_root,
        cli_executor=args.executor,
        cli_models=args.models,
        cli_judge_model=getattr(args, "judge_model", None),
        plugin_name=plugin_id,
    )
    executor = resolved_cfg["executor"]
    models = list(resolved_cfg["models"])

    if args.command == "adversarial":
        if executor in HOST_AGENT_EXECUTORS:
            pf = preflight(args.repo_root, skill=args.skill, require_waza_cli=True)
            if not pf["passed"]:
                print(json.dumps({"passed": False, "preflight": pf}, indent=2))
                return 1
            packets = [
                prepare_adversarial_host_run(
                    args.repo_root,
                    skill=args.skill,
                    packs=args.packs,
                    executor=executor,
                    model=m,
                    run_id=args.run_id,
                    output_dir=getattr(args, "output_dir", None),
                )
                for m in models
            ]
            print(json.dumps({"mode": "host-agent-adversarial-prepared", "config": resolved_cfg, "packets": packets}, indent=2))
            return 0
        out = run_adversarial_cli_multi_model(
            args.repo_root,
            skill=args.skill,
            packs=args.packs,
            executor=executor,
            models=models,
            run_id=args.run_id,
        )
        print(json.dumps(out, indent=2))
        return 0 if out["all_passed"] else 1

    if args.command == "prepare" or executor in HOST_AGENT_EXECUTORS:
        pf = preflight(args.repo_root, skill=args.skill, require_waza_cli=False)
        if not pf["passed"]:
            print(json.dumps({"passed": False, "preflight": pf}, indent=2))
            return 1
        packets = [
            prepare_host_run(
                args.repo_root,
                skill=args.skill,
                suite_kind=args.suite,
                executor=executor,
                model=m,
                run_id=args.run_id,
                output_dir=getattr(args, "output_dir", None),
            )
            for m in models
        ]
        print(json.dumps({"mode": "host-agent-prepared", "config": resolved_cfg, "packets": packets}, indent=2))
        return 0

    out = run_waza_cli_multi_model(
        args.repo_root,
        skill=args.skill,
        suite_kind=args.suite,
        executor=executor,
        models=models,
        judge_model=resolved_cfg["judgeModel"],
        run_id=args.run_id,
    )
    print(json.dumps(out, indent=2))
    return 0 if out["all_passed"] else 1
