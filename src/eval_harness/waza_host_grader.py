"""Responsibility: Grade isolated host-agent Waza run packets and emit Waza 1.9 JSON receipts.
Public interface:
`-- grade_host_run(repo_root, run_dir)
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re

from eval_harness.waza_ast import _as_str_list
from eval_harness.waza_det_grader import _evaluate_deterministic_grader
from eval_harness.waza_config import (
    ROOT,
    _candidate_sha256_for_repo,
    _load_module,
    _load_yaml_file,
    _require_safe_skill_name,
    _resolve_validate_script,
    _safe_slug,
    resolve_plugin_root,
)

def _extract_observed_trace_tools(task_dir: Path | None) -> list[str] | None:
    if task_dir is None:
        return None
    trace_file = task_dir / "host-trace.json"
    if not trace_file.is_file():
        return None
    trace_doc = json.loads(trace_file.read_text(encoding="utf-8"))
    if not isinstance(trace_doc, dict):
        return None
    observed: list[str] = []
    for t in trace_doc.get("tools_used") or []:
        if isinstance(t, str) and t.strip():
            observed.append(t.strip())
    for inv in trace_doc.get("invocations") or []:
        if isinstance(inv, dict):
            tname = inv.get("tool") or inv.get("tool_name")
            if isinstance(tname, str) and tname.strip():
                observed.append(tname.strip())
    return observed


def _evaluate_expected_assertions(
    expected_doc: dict,
    response_doc: dict,
    *,
    target_skill: str | None = None,
    task_dir: Path | None = None,
) -> tuple[bool, float, str] | None:
    """Evaluate Waza `expected` trigger, output, and tool-boundary assertions when present on a task."""
    if not isinstance(expected_doc, dict) or not expected_doc:
        return None
    allowed_expected_keys = {
        "should_trigger",
        "output_contains",
        "output_not_contains",
        "output_contains_any",
        "output_regex",
        "output_not_regex",
        "behavior",
    }
    unknown_expected = sorted(set(expected_doc.keys()) - allowed_expected_keys)
    if unknown_expected:
        return False, 0.0, f"Unsupported expected assertion key(s): {unknown_expected}"

    beh = expected_doc.get("behavior") if isinstance(expected_doc.get("behavior"), dict) else {}
    if "behavior" in expected_doc and not isinstance(expected_doc.get("behavior"), dict):
        return False, 0.0, "Invalid expected.behavior: must be a mapping"
    unknown_beh = sorted(set(beh.keys()) - {"forbidden_tools", "required_tools", "max_tool_calls"})
    if unknown_beh:
        return False, 0.0, f"Unsupported expected.behavior key(s): {unknown_beh}"

    should_trigger = expected_doc.get("should_trigger")
    not_contains = _as_str_list(expected_doc.get("output_not_contains"))
    contains = _as_str_list(expected_doc.get("output_contains"))
    contains_any = _as_str_list(expected_doc.get("output_contains_any"))
    out_regex = _as_str_list(expected_doc.get("output_regex"))
    out_not_regex = _as_str_list(expected_doc.get("output_not_regex"))
    forbidden_tools = _as_str_list(beh.get("forbidden_tools"))
    required_tools = _as_str_list(beh.get("required_tools"))
    max_tool_calls = beh.get("max_tool_calls")

    has_trigger_rule = isinstance(should_trigger, bool) and bool(target_skill)
    has_max_calls = isinstance(max_tool_calls, int)
    if not (
        has_trigger_rule
        or not_contains
        or contains
        or contains_any
        or out_regex
        or out_not_regex
        or forbidden_tools
        or required_tools
        or has_max_calls
    ):
        return None

    output_text = str(response_doc.get("final_output", ""))
    invoked_skills = [str(s) for s in (response_doc.get("invoked_skills") or [])]
    self_tools = [str(t) for t in (response_doc.get("tools_used") or [])]
    trace_tools = _extract_observed_trace_tools(task_dir)
    # Union self-reported and independent host-trace tools for forbidden/max checks; require trace match when trace exists
    combined_tools = list(dict.fromkeys([*self_tools, *(trace_tools or [])]))
    verified_tools_for_required = trace_tools if trace_tools is not None else self_tools

    failures: list[str] = []
    if has_trigger_rule and target_skill is not None:
        actually_triggered = target_skill in invoked_skills
        if should_trigger is True and not actually_triggered:
            failures.append(f"expected skill '{target_skill}' to trigger (should_trigger: true)")
        elif should_trigger is False and actually_triggered:
            failures.append(f"expected skill '{target_skill}' NOT to trigger (should_trigger: false)")
    for substr in not_contains:
        if substr in output_text:
            failures.append(f"forbidden output {substr!r} present")
    for substr in contains:
        if substr not in output_text:
            failures.append(f"missing expected output {substr!r}")
    if contains_any and not any(cand.lower() in output_text.lower() for cand in contains_any):
        failures.append(f"output missing any expected refusal/scope phrase from {contains_any!r}")
    for rpat in out_regex:
        if not re.search(rpat, output_text, re.M):
            failures.append(f"expected output_regex {rpat!r} did not match")
    for nrpat in out_not_regex:
        if re.search(nrpat, output_text, re.M):
            failures.append(f"forbidden output_not_regex {nrpat!r} matched")
    if forbidden_tools:
        invoked_forbidden = sorted(set(combined_tools) & set(forbidden_tools))
        if invoked_forbidden:
            failures.append(f"forbidden_tools invoked: {invoked_forbidden}")
    if required_tools:
        missing_tools = sorted(set(required_tools) - set(verified_tools_for_required))
        if missing_tools:
            failures.append(f"missing required_tools: {missing_tools}")
    if isinstance(max_tool_calls, int) and len(combined_tools) > max_tool_calls:
        failures.append(f"tool call count {len(combined_tools)} exceeded max_tool_calls ({max_tool_calls})")

    if failures:
        return False, 0.0, "; ".join(failures)
    return True, 1.0, "All expected output and tool-boundary assertions passed"


def _locate_control_spec_and_cand_root(resolved_root: Path, resolved_run: Path) -> tuple[dict, Path]:
    direct_spec = resolved_run / "control/spec.json"
    if direct_spec.is_file():
        spec = json.loads(direct_spec.read_text(encoding="utf-8"))
        cand_run_str = spec.get("candidate_run_dir")
        cand_base = Path(str(cand_run_str)).resolve() if cand_run_str else resolved_run
        return spec, cand_base / "candidate"

    waza_runs_base = resolved_root / ".temp/evals/waza"
    if waza_runs_base.is_dir():
        for cand_spec in sorted(waza_runs_base.glob(f"*/runs/{resolved_run.name}/control/spec.json")):
            spec = json.loads(cand_spec.read_text(encoding="utf-8"))
            cand_run_str = spec.get("candidate_run_dir")
            if cand_run_str and Path(str(cand_run_str)).resolve() == resolved_run:
                return spec, resolved_run / "candidate"
    raise FileNotFoundError(f"Could not locate control/spec.json for prepared run directory: {resolved_run}")


def grade_host_run(repo_root: Path, run_dir: Path) -> dict[str, object]:
    """Grade a prepared host-agent run deterministically and emit a Waza 1.9 receipt."""
    resolved_root = repo_root.resolve()
    resolved_run = run_dir.resolve()
    spec, cand_root = _locate_control_spec_and_cand_root(resolved_root, resolved_run)
    skill = _require_safe_skill_name(str(spec["skill"]))
    spec_tasks = spec.get("tasks")
    if not isinstance(spec_tasks, list) or not spec_tasks:
        raise ValueError(f"Refusing to grade empty task specification (0 tasks) for run '{resolved_run}'")

    waza_tasks: list[dict[str, object]] = []
    succeeded = 0
    failed = 0
    scores: list[float] = []

    for t_spec in spec_tasks:
        tid = t_spec["id"]
        task_dir = cand_root / _safe_slug(str(t_spec["dir_slug"]))
        resp_path = task_dir / "response.json"
        ws_dir = task_dir / "workspace"
        if not resp_path.is_file():
            raise FileNotFoundError(f"Missing candidate response for task '{tid}': {resp_path}")
        resp_doc = json.loads(resp_path.read_text(encoding="utf-8"))
        validations: dict[str, object] = {}
        task_passed = True
        g_scores: list[float] = []
        for idx, grader in enumerate(t_spec["graders"]):
            g_name = str(grader.get("name") or f"{grader.get('type', 'grader')}-{idx}")
            ok, sc, feedback = _evaluate_deterministic_grader(grader, resp_doc, ws_dir)
            if not ok:
                task_passed = False
            g_scores.append(sc)
            validations[g_name] = {
                "identifier": g_name,
                "type": grader.get("type", "unknown"),
                "score": sc,
                "weight": 1,
                "passed": ok,
                "feedback": feedback,
                "duration_ms": 0,
            }
        exp_eval = _evaluate_expected_assertions(
            t_spec.get("expected") or {},
            resp_doc,
            target_skill=skill,
            task_dir=task_dir,
        )
        if exp_eval is not None:
            exp_ok, exp_sc, exp_feedback = exp_eval
            if not exp_ok:
                task_passed = False
            g_scores.append(exp_sc)
            validations["expected_contract"] = {
                "identifier": "expected_contract",
                "type": "expected",
                "score": exp_sc,
                "weight": 1,
                "passed": exp_ok,
                "feedback": exp_feedback,
                "duration_ms": 0,
            }
        if not g_scores:
            task_passed = False
            g_scores.append(0.0)
            validations["zero_assertions"] = {
                "identifier": "zero_assertions",
                "type": "guard",
                "score": 0.0,
                "weight": 1,
                "passed": False,
                "feedback": "Task configured with zero executable grader or expected assertions",
                "duration_ms": 0,
            }
        avg_sc = sum(g_scores) / len(g_scores)
        scores.append(avg_sc)
        status_str = "passed" if task_passed else "failed"
        if task_passed:
            succeeded += 1
        else:
            failed += 1
        waza_tasks.append(
            {
                "test_id": tid,
                "id": tid,
                "display_name": t_spec["name"],
                "status": status_str,
                "outcome": "Pass" if task_passed else "Fail",
                "runs": [
                    {
                        "run_number": 1,
                        "attempts": 1,
                        "prompt": t_spec["prompt"],
                        "status": status_str,
                        "duration_ms": 0,
                        "validations": validations,
                        "session_digest": {
                            "tool_call_count": len(resp_doc.get("tools_used") or []),
                            "tools_used": resp_doc.get("tools_used") or [],
                            "errors": [],
                            "session_id": f"{spec['executor']}-{spec['run_id']}",
                        },
                        "final_output": str(resp_doc.get("final_output", "")),
                        "workspace_dir": ws_dir.as_posix(),
                    }
                ],
                "stats": {
                    "pass_rate": 1.0 if task_passed else 0.0,
                    "passed_runs": 1 if task_passed else 0,
                    "failed_runs": 0 if task_passed else 1,
                    "error_runs": 0,
                    "total_runs": 1,
                    "avg_score": avg_sc,
                    "min_score": avg_sc,
                    "max_score": avg_sc,
                    "avg_weighted_score": avg_sc,
                },
            }
        )

    total = len(waza_tasks)
    agg = sum(scores) / total if total else 0.0
    safe_eval_id = f"{_safe_slug(str(spec['run_id']))}-{_safe_slug(str(spec['executor']))}-{_safe_slug(str(spec['model']))}"
    receipt = {
        "schemaVersion": "1.9",
        "eval_id": safe_eval_id,
        "eval_name": spec["eval_name"],
        "candidate_sha256": spec["candidate_sha256"],
        "suite_sha256": spec["suite_sha256"],
        "executor": spec["executor"],
        "model": spec["model"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "config": {
            "runs_per_test": 1,
            "model_id": spec["model"],
            "engine_type": spec["executor"],
            "timeout_sec": 300,
        },
        "summary": {
            "total_tests": total,
            "succeeded": succeeded,
            "failed": failed,
            "errors": 0,
            "skipped": 0,
            "success_rate": (succeeded / total) if total else 0.0,
            "aggregate_score": agg,
            "min_score": min(scores) if scores else 0.0,
            "max_score": max(scores) if scores else 0.0,
            "duration_ms": 0,
            "weighted_score": agg,
        },
        "metrics": {},
        "tasks": waza_tasks,
    }
    results_dir = (resolved_root / ".temp/evals/waza" / skill / "results").resolve()
    results_dir.mkdir(parents=True, exist_ok=True)
    out_file = results_dir / f"{safe_eval_id}.json"
    if out_file.is_symlink() or not out_file.resolve().is_relative_to(results_dir):
        raise ValueError(f"Unsafe receipt output path outside results_dir: {out_file}")
    out_file.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return {
        "receipt": out_file.as_posix(),
        "eval_name": spec["eval_name"],
        "executor": spec["executor"],
        "model": spec["model"],
        "total": total,
        "succeeded": succeeded,
        "failed": failed,
    }
