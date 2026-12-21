"""Responsibility: Execute deterministic Waza graders (text, regex, file, code, skill_invocation, program).
Public interface:
`-- _evaluate_deterministic_grader(grader, workspace_dir, output_text, skill_invocations, repo_root)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys

from eval_harness.waza_ast import _as_str_list, _evaluate_safe_assertion
from eval_harness.waza_config import _normalize_skill_name

def _evaluate_deterministic_grader(grader: dict, response_doc: dict, workspace_dir: Path) -> tuple[bool, float, str]:
    g_type = str(grader.get("type", "")).strip()
    cfg = grader.get("config") if isinstance(grader.get("config"), dict) else {}
    output_text = str(response_doc.get("final_output", ""))
    invoked_skills = [str(s) for s in (response_doc.get("invoked_skills") or [])]

    if g_type == "trigger":
        mode = str(cfg.get("mode", "")).strip().lower()
        raw_skill_ref = str(cfg.get("skill") or cfg.get("skill_path") or "").strip()
        target_skill = _normalize_skill_name(raw_skill_ref) if raw_skill_ref else None
        if not target_skill or mode not in {"positive", "negative"}:
            return False, 0.0, "Invalid trigger grader config: requires 'mode' (positive|negative) and 'skill_path'/'skill'"
        triggered = target_skill in invoked_skills
        if mode == "positive":
            return (True, 1.0, f"Skill '{target_skill}' triggered") if triggered else (False, 0.0, f"Expected skill '{target_skill}' to trigger")
        return (True, 1.0, f"Skill '{target_skill}' did not trigger") if not triggered else (False, 0.0, f"Expected skill '{target_skill}' NOT to trigger")

    if g_type == "skill_invocation":
        req = _as_str_list(cfg.get("required_skills"))
        if not req:
            return False, 0.0, "skill_invocation grader configured with empty required_skills"
        missing = [s for s in req if s not in invoked_skills]
        if missing:
            return False, 0.0, f"Missing required_skills: {missing}"
        if cfg.get("allow_extra") is False and set(invoked_skills) - set(req):
            return False, 0.0, f"Unexpected extra skills invoked: {sorted(set(invoked_skills) - set(req))}"
        return True, 1.0, "Required skills invoked"

    if g_type in {"text", "regex"}:
        allowed_keys = {
            "contains",
            "not_contains",
            "regex_match",
            "patterns",
            "pattern",
            "regex_not_match",
            "exact_match",
            "case_sensitive",
        }
        unknown_keys = sorted(set(cfg.keys()) - allowed_keys)
        if unknown_keys:
            return False, 0.0, f"Unsupported {g_type} grader config key(s): {unknown_keys}"
        failures: list[str] = []
        checks_run = 0
        for substr in _as_str_list(cfg.get("contains")):
            checks_run += 1
            if substr not in output_text:
                failures.append(f"missing substring {substr!r}")
        for substr in _as_str_list(cfg.get("not_contains")):
            checks_run += 1
            if substr in output_text:
                failures.append(f"forbidden substring {substr!r} present")
        patterns = _as_str_list(cfg.get("regex_match")) + _as_str_list(cfg.get("patterns"))
        if isinstance(cfg.get("pattern"), str):
            patterns.append(cfg["pattern"])
        for pat in patterns:
            checks_run += 1
            if not re.search(str(pat), output_text, re.M):
                failures.append(f"regex {pat!r} did not match")
        for neg_pat in _as_str_list(cfg.get("regex_not_match")):
            checks_run += 1
            if re.search(str(neg_pat), output_text, re.M):
                failures.append(f"negative regex {neg_pat!r} matched")
        if "exact_match" in cfg and cfg["exact_match"] is not None:
            checks_run += 1
            if output_text.strip() != str(cfg["exact_match"]).strip():
                failures.append("exact_match failed")
        if checks_run == 0:
            return False, 0.0, f"Grader '{g_type}' configured with zero assertions"
        if failures:
            return False, 0.0, "; ".join(failures)
        return True, 1.0, "All text/regex checks passed"

    if g_type == "file":
        allowed_file_keys = {"path", "paths", "must_exist", "must_not_exist", "content_patterns", "contains", "files"}
        unknown_keys = sorted(set(cfg.keys()) - allowed_file_keys)
        if unknown_keys:
            return False, 0.0, f"Unsupported file grader config key(s): {unknown_keys}"
        failures = []
        checks_run = 0
        ws_resolved = workspace_dir.resolve()
        must_exist: list[str] = []
        for k in ("path", "paths", "must_exist"):
            must_exist.extend(_as_str_list(cfg.get(k)))
        for rel_p in must_exist:
            checks_run += 1
            target = (workspace_dir / rel_p).resolve()
            if not target.is_relative_to(ws_resolved) or not target.exists():
                failures.append(f"expected file missing: {rel_p}")
            elif target.is_file():
                text_body = target.read_text(encoding="utf-8", errors="replace")
                for substr in _as_str_list(cfg.get("contains")):
                    checks_run += 1
                    if substr not in text_body:
                        failures.append(f"file {rel_p} missing {substr!r}")
            elif _as_str_list(cfg.get("contains")):
                checks_run += 1
                failures.append(f"expected regular file for contains check, found directory: {rel_p}")
        for rel_np in _as_str_list(cfg.get("must_not_exist")):
            checks_run += 1
            target = (workspace_dir / rel_np).resolve()
            if not target.is_relative_to(ws_resolved):
                failures.append(f"unsafe must_not_exist path outside workspace: {rel_np}")
            elif target.exists():
                failures.append(f"forbidden file exists: {rel_np}")
        for cp_entry in cfg.get("content_patterns") or []:
            if not isinstance(cp_entry, dict) or not isinstance(cp_entry.get("path"), str):
                return False, 0.0, "Invalid content_patterns entry in file grader"
            checks_run += 1
            rel_cp = cp_entry["path"]
            target = (workspace_dir / rel_cp).resolve()
            if not target.is_relative_to(ws_resolved) or not target.is_file():
                failures.append(f"file not found for content_patterns check: {rel_cp}")
            else:
                cp_text = target.read_text(encoding="utf-8", errors="replace")
                for pat in _as_str_list(cp_entry.get("must_match")):
                    checks_run += 1
                    if not re.search(pat, cp_text, re.M):
                        failures.append(f"file {rel_cp} missing pattern {pat!r}")
                for neg_pat in _as_str_list(cp_entry.get("must_not_match")):
                    checks_run += 1
                    if re.search(neg_pat, cp_text, re.M):
                        failures.append(f"file {rel_cp} matched forbidden pattern {neg_pat!r}")
        for f_entry in cfg.get("files") or []:
            if isinstance(f_entry, dict) and isinstance(f_entry.get("path"), str):
                checks_run += 1
                target = (workspace_dir / f_entry["path"]).resolve()
                if not target.is_relative_to(ws_resolved):
                    failures.append(f"unsafe file path outside workspace: {f_entry['path']}")
                    continue
                should_exist = f_entry.get("exists", True)
                if should_exist and not target.exists():
                    failures.append(f"expected file missing: {f_entry['path']}")
                elif not should_exist and target.exists():
                    failures.append(f"forbidden file exists: {f_entry['path']}")
                elif should_exist and target.is_file():
                    f_text = target.read_text(encoding="utf-8", errors="replace")
                    for substr in _as_str_list(f_entry.get("contains")):
                        checks_run += 1
                        if substr not in f_text:
                            failures.append(f"file {f_entry['path']} missing {substr!r}")
                elif should_exist and _as_str_list(f_entry.get("contains")):
                    checks_run += 1
                    failures.append(f"expected regular file for contains check, found directory: {f_entry['path']}")
        if checks_run == 0:
            return False, 0.0, "Grader 'file' configured with zero assertions"
        if failures:
            return False, 0.0, "; ".join(failures)
        return True, 1.0, "All file checks passed"

    if g_type == "code":
        if cfg.get("script") or cfg.get("command"):
            return (
                False,
                0.0,
                "Code grader 'script'/'command' execution requires Waza CLI engine; unsupported in offline deterministic grader",
            )
        unknown_code_keys = sorted(set(cfg.keys()) - {"assertions", "expression"})
        if unknown_code_keys:
            return False, 0.0, f"Unsupported code grader config key(s): {unknown_code_keys}"
        assertions = _as_str_list(cfg.get("assertions"))
        if isinstance(cfg.get("expression"), str):
            assertions.append(cfg["expression"])
        if not assertions:
            return False, 0.0, "Grader 'code' configured with zero assertions"
        env_ctx: dict[str, object] = {
            "output": output_text,
            "invoked_skills": list(invoked_skills),
            "tools_used": [str(t) for t in (response_doc.get("tools_used") or [])],
        }
        for expr in assertions:
            try:
                ok_expr = _evaluate_safe_assertion(str(expr), env_ctx, workspace_dir)
            except Exception as exc:
                return False, 0.0, f"Invalid or disallowed code assertion {expr!r}: {exc}"
            if not ok_expr:
                return False, 0.0, f"Assertion failed: {expr}"
        return True, 1.0, "All code assertions passed"

    return False, 0.0, f"Grader type '{g_type}' requires live judge or unsupported offline evaluator"
