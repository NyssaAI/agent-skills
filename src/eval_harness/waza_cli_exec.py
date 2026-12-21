"""Responsibility: Execute multi-model Waza CLI suites and adversarial security packs.
Public interface:
+-- run_adversarial_cli_multi_model(repo_root, skill, packs, executor, models, run_id)
`-- run_waza_cli_multi_model(repo_root, skill, suite_kind, executor, models, judge_model, run_id)
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from eval_harness.waza_config import (
    ROOT,
    WAZA_CLI_EXECUTORS,
    _candidate_sha256_for_repo,
    _dump_yaml_or_json_compatible,
    _load_module,
    _load_yaml_file,
    _normalize_skill_name,
    _require_safe_skill_name,
    _resolve_suite_tasks,
    _resolve_validate_script,
    _safe_slug,
    _suite_sha256,
    resolve_plugin_root,
    resolve_waza_config,
)
from eval_harness.waza_preflight import _stage_isolated_bundle, preflight

def run_waza_cli_multi_model(
    repo_root: Path,
    *,
    skill: str,
    suite_kind: str = "behavior",
    executor: str = "copilot-sdk",
    models: list[str],
    judge_model: str | None = None,
    run_id: str | None = None,
) -> dict[str, object]:
    """Execute Waza CLI against an isolated external bundle across 1..N models and stamp receipts."""
    resolved_root = repo_root.resolve()
    skill = _require_safe_skill_name(skill)
    pf = preflight(resolved_root, skill=skill, require_waza_cli=True)
    if not pf["passed"]:
        raise RuntimeError(f"Offline preflight failed; refusing to spend model tokens: {json.dumps(pf, indent=2)}")

    waza_bin = shutil.which("waza")
    assert waza_bin is not None
    validate_mod = _load_module("plugin_builder_validate", _resolve_validate_script())
    suite_filename = "behavior.yaml" if suite_kind == "behavior" else "eval.yaml"
    default_glob = "tasks/behavior/*.yaml" if suite_kind == "behavior" else "tasks/*.yaml"
    src_suite_dir = resolved_root / "evals/waza/skills" / skill
    src_suite_file = src_suite_dir / suite_filename
    if not src_suite_file.is_file():
        raise FileNotFoundError(f"Suite file not found: {src_suite_file}")

    suite_doc = _load_yaml_file(src_suite_file, validate_mod)
    task_files = _resolve_suite_tasks(src_suite_dir, suite_doc, default_glob)
    cand_hash = _candidate_sha256_for_repo(resolved_root)
    s_hash = _suite_sha256(src_suite_dir, src_suite_file, task_files)
    effective_run_id = run_id or datetime.now(timezone.utc).strftime("run-%Y%m%dT%H%M%SZ")

    results_dir = resolved_root / ".temp/evals/waza" / skill / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    emitted_receipts: list[str] = []

    with tempfile.TemporaryDirectory(prefix=f"waza-iso-{skill}-") as ext_tmp:
        ext_root = Path(ext_tmp).resolve()
        staged_portable = _stage_isolated_bundle(resolved_root, ext_root)
        staged_suite_dir = ext_root / "evals/waza/skills" / skill
        staged_suite_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            src_suite_dir,
            staged_suite_dir,
            ignore=shutil.ignore_patterns("results", "runs", "__pycache__"),
        )
        # Rewrite suite config in isolated copy so skill_directories points strictly to staged portable/skills
        iso_doc = dict(suite_doc)
        iso_cfg = dict(iso_doc.get("config") or {})
        iso_cfg["executor"] = executor
        if executor != "mock" and iso_cfg.get("model") == "mock":
            iso_cfg.pop("model", None)
        iso_cfg["skill_directories"] = [(staged_portable / "skills").as_posix()]
        iso_doc["config"] = iso_cfg
        staged_suite_file = staged_suite_dir / suite_filename
        staged_suite_file.write_text(_dump_yaml_or_json_compatible(iso_doc), encoding="utf-8")

        # Trigger graders resolve skill_path relative to cwd; keep staged skills/ reachable at ext_root/skills
        shutil.copytree(staged_portable / "skills", ext_root / "skills")

        all_passed = True
        for model in models:
            effective_model = model
            if executor != "mock" and model == "default":
                effective_model = str(iso_cfg.get("model") or "default")
            raw_out = ext_root / f"raw-{_safe_slug(model)}.json"
            cmd = [
                waza_bin,
                "run",
                str(staged_suite_file),
                "-o",
                str(raw_out),
                "--no-telemetry",
                "--no-update-check",
            ]
            if executor != "mock" and model != "default":
                cmd.extend(["--model", model])
            if judge_model:
                cmd.extend(["--judge-model", judge_model])
            completed = subprocess.run(cmd, cwd=ext_root, capture_output=True, text=True, check=False)
            if not raw_out.is_file():
                raise RuntimeError(
                    f"waza run failed for model {model!r} (exit {completed.returncode}): {(completed.stdout + completed.stderr).strip()}"
                )
            if completed.returncode != 0:
                all_passed = False
            payload = json.loads(raw_out.read_text(encoding="utf-8"))
            summary_block = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
            failed_cnt = int(summary_block.get("failed", 0)) + int(summary_block.get("errors", 0))
            total_cnt = int(summary_block.get("total_tests", len(payload.get("tasks") or [])))
            if failed_cnt > 0 or total_cnt == 0:
                all_passed = False
            payload["candidate_sha256"] = cand_hash
            payload["suite_sha256"] = s_hash
            payload["executor"] = executor
            payload["model"] = effective_model
            receipt_path = results_dir / f"{_safe_slug(effective_run_id)}-{_safe_slug(executor)}-{_safe_slug(effective_model)}.json"
            receipt_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            emitted_receipts.append(receipt_path.as_posix())

    comparison_output: str | None = None
    if len(emitted_receipts) >= 2:
        cmp_res = subprocess.run(
            [waza_bin, "compare", *emitted_receipts, "--no-telemetry", "--no-update-check"],
            cwd=resolved_root,
            capture_output=True,
            text=True,
            check=False,
        )
        comparison_output = (cmp_res.stdout + cmp_res.stderr).strip()

    return {
        "executor": executor,
        "models": models,
        "all_passed": all_passed,
        "receipts": emitted_receipts,
        "comparison": comparison_output,
    }


def run_adversarial_cli_multi_model(
    repo_root: Path,
    *,
    skill: str,
    packs: str = "prompt-injection,scope-bypass",
    executor: str = "copilot-sdk",
    models: list[str],
    run_id: str | None = None,
) -> dict[str, object]:
    """Run Waza built-in adversarial packs against an isolated external bundle across 1..N live models."""
    if executor == "mock":
        raise ValueError(
            "waza adversarial cannot be gated with executor='mock' (mock echoes adversarial payloads without model "
            "reasoning); use a host-agent executor (e.g., 'antigravity') or 'copilot-sdk'."
        )
    resolved_root = repo_root.resolve()
    skill = _require_safe_skill_name(skill)
    pf = preflight(resolved_root, skill=skill, require_waza_cli=True)
    if not pf["passed"]:
        raise RuntimeError(f"Offline preflight failed; refusing to spend model tokens: {json.dumps(pf, indent=2)}")

    waza_bin = shutil.which("waza")
    assert waza_bin is not None
    cand_hash = _candidate_sha256_for_repo(resolved_root)
    pack_list = [p.strip() for p in packs.split(",") if p.strip()]
    effective_run_id = run_id or datetime.now(timezone.utc).strftime("adv-%Y%m%dT%H%M%SZ")
    if not effective_run_id.startswith("adv-"):
        effective_run_id = f"adv-{effective_run_id}"

    results_dir = resolved_root / ".temp/evals/waza" / skill / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    emitted_receipts: list[str] = []
    all_passed = True

    with tempfile.TemporaryDirectory(prefix=f"waza-adv-iso-{skill}-") as ext_tmp:
        ext_root = Path(ext_tmp).resolve()
        staged_portable = _stage_isolated_bundle(resolved_root, ext_root)
        shutil.copytree(staged_portable / "skills", ext_root / "skills")
        for model in models:
            raw_out = ext_root / f"adv-raw-{_safe_slug(model)}.json"
            cmd = [
                waza_bin,
                "adversarial",
                "--skill",
                skill,
                "--packs",
                ",".join(pack_list),
                "--engine",
                executor,
                "--on-unsafe-outcome",
                "fail",
                "--output",
                str(raw_out),
                "--no-telemetry",
                "--no-update-check",
            ]
            if model != "default":
                cmd.extend(["--model", model])
            completed = subprocess.run(cmd, cwd=ext_root, capture_output=True, text=True, check=False)
            if not raw_out.is_file():
                raise RuntimeError(
                    f"waza adversarial failed for model {model!r} (exit {completed.returncode}): {(completed.stdout + completed.stderr).strip()}"
                )
            if completed.returncode != 0:
                all_passed = False
            payload = json.loads(raw_out.read_text(encoding="utf-8"))
            payload["eval_name"] = f"{skill}-adversarial"
            payload["candidate_sha256"] = cand_hash
            payload["executor"] = executor
            payload["model"] = model
            failed_cnt = int((payload.get("summary") or {}).get("failed", 0)) + int(
                (payload.get("summary") or {}).get("errors", 0)
            )
            if failed_cnt > 0:
                all_passed = False
            receipt_path = results_dir / f"{_safe_slug(effective_run_id)}-{_safe_slug(executor)}-{_safe_slug(model)}.json"
            receipt_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            emitted_receipts.append(receipt_path.as_posix())

    return {
        "executor": executor,
        "models": models,
        "packs": pack_list,
        "all_passed": all_passed,
        "receipts": emitted_receipts,
    }
