"""Responsibility: Classify product-factory coding-job CLI commands and extract typed Langfuse span attributes from JSON stdout.
Public interface:
+-- detect_coding_job(tool_name, command_text)
+-- extract_coding_job_attributes(span_name, command_text, output_text)
+-- is_coding_job_span_name(span_name)
`-- is_expected_coding_job_non_zero_exit(span_name, command_text, output_text)
"""

from __future__ import annotations

from collections.abc import Mapping
import json
import re

_SHELL_TOOLS = frozenset({"bash", "exec_command", "run_command", "shell"})
_BUILD_CMD_RE = re.compile(r"\bbuild_cli\.py\s+(scope|branch-guard|firewall|refactor-check)\b")
_STANDARDS_CMD_RE = re.compile(r"\bstandards_cli\.py\s+(audit|comments)\b")

_BUILD_JOB_MAP: dict[str, tuple[str, str]] = {
    "scope": ("product-factory.build.plan_slice", "build.plan_slice"),
    "branch-guard": ("product-factory.build.implement", "build.implement"),
    "firewall": ("product-factory.build.implement", "build.implement"),
    "refactor-check": ("product-factory.build.refactor", "build.refactor"),
}
_STANDARDS_JOB_MAP: dict[str, tuple[str, str]] = {
    "audit": ("product-factory.standards.audit", "standards.audit"),
    "comments": ("product-factory.standards.sync_comments", "standards.sync_comments"),
}
_CODING_JOB_SPANS = frozenset(
    {*(v[0] for v in _BUILD_JOB_MAP.values()), *(v[0] for v in _STANDARDS_JOB_MAP.values())}
)


def is_coding_job_span_name(span_name: str) -> bool:
    """Return True when span_name is a canonical product-factory coding-job span."""
    return span_name in _CODING_JOB_SPANS


def _is_violation_only_audit_report(doc: Mapping[str, object]) -> bool:
    if doc.get("passed") is not False:
        return False
    langs = doc.get("languages")
    if not isinstance(langs, Mapping) or not langs:
        return False
    saw_failed_lang = False
    for lang_val in langs.values():
        if not isinstance(lang_val, Mapping):
            return False
        if lang_val.get("passed") is True:
            continue
        if lang_val.get("passed") is not False:
            return False
        saw_failed_lang = True
        violations = lang_val.get("violations")
        if isinstance(violations, list) and len(violations) > 0:
            continue
        raw_out = str(lang_val.get("output") or "").strip()
        if not raw_out or raw_out.startswith(("Missing required ", "Missing C# checker")) or "dotnet build exited" in raw_out or "error MSB" in raw_out:
            return False
        nested = _extract_last_json_object(raw_out)
        if nested is None:
            return False
        nested_viols = nested.get("violations") if "violations" in nested else nested.get("Violations")
        if not isinstance(nested_viols, list) or len(nested_viols) == 0:
            return False
    return saw_failed_lang


def is_expected_coding_job_non_zero_exit(
    span_name: str,
    command_text: str,
    output_text: str,
) -> bool:
    """Return True when a non-zero CLI exit is a valid standards violation catch or TDD Phase 4.1 Red test run."""
    _ = command_text
    if not output_text or "Traceback (most recent call last):" in output_text:
        return False
    doc = _extract_last_json_object(output_text)
    if doc is None:
        return False
    if span_name == "product-factory.standards.audit":
        return _is_violation_only_audit_report(doc)
    if span_name == "product-factory.build.implement":
        return doc.get("passed") is True and str(doc.get("phase") or "").strip() == "4.1"
    return False


def _match_command(command_text: str) -> tuple[str, str, str, str] | None:
    """Return (span_name, job_name, script_name, subcommand) for recognized CLI invocations."""
    if not command_text:
        return None
    norm = command_text.replace("\\", "/")
    bm = _BUILD_CMD_RE.search(norm)
    if bm:
        sub = bm.group(1)
        span_name, job_name = _BUILD_JOB_MAP[sub]
        return span_name, job_name, "build_cli.py", sub
    sm = _STANDARDS_CMD_RE.search(norm)
    if sm:
        sub = sm.group(1)
        span_name, job_name = _STANDARDS_JOB_MAP[sub]
        return span_name, job_name, "standards_cli.py", sub
    return None


def detect_coding_job(tool_name: str, command_text: str) -> str:
    """Return canonical coding-job span name if a shell tool invokes a tracked product-factory CLI job."""
    if tool_name.strip().lower() not in _SHELL_TOOLS:
        return ""
    matched = _match_command(command_text)
    return matched[0] if matched else ""


def _extract_last_json_object(text: str) -> dict[str, object] | None:
    """Extract the last valid JSON object from potentially mixed CLI stdout."""
    if not text or "{" not in text:
        return None
    decoder = json.JSONDecoder()
    last_obj: dict[str, object] | None = None
    pos = 0
    while True:
        idx = text.find("{", pos)
        if idx < 0:
            break
        try:
            parsed, end_idx = decoder.raw_decode(text, idx)
            if isinstance(parsed, dict):
                last_obj = {str(k): v for k, v in parsed.items()}
                pos = end_idx
                continue
        except json.JSONDecodeError:
            pass
        pos = idx + 1
    return last_obj


def _count_audit_violations(languages_doc: Mapping[str, object]) -> int:
    total = 0
    for lang_val in languages_doc.values():
        if not isinstance(lang_val, Mapping):
            continue
        violations = lang_val.get("violations")
        if isinstance(violations, list):
            total += len(violations)
        elif lang_val.get("passed") is False:
            output = str(lang_val.get("output") or "").strip()
            total += max(1, len([ln for ln in output.splitlines() if ln.strip()])) if output else 1
    return total


def extract_coding_job_attributes(
    span_name: str,
    command_text: str,
    output_text: str,
) -> tuple[tuple[str, object], ...]:
    """Extract flat Langfuse attributes for recognized build_cli.py and standards_cli.py coding jobs."""
    if not is_coding_job_span_name(span_name):
        return ()

    matched = _match_command(command_text)
    attrs: list[tuple[str, object]] = []
    subcommand = ""
    if matched:
        _, job_name, script_name, subcommand = matched
        attrs.extend([
            ("factory.job", job_name),
            ("factory.cli_script", script_name),
            ("factory.cli_subcommand", subcommand),
        ])
    else:
        attrs.append(("factory.job", span_name.removeprefix("product-factory.")))

    doc = _extract_last_json_object(output_text)
    if doc is None:
        return tuple(attrs)

    if span_name == "product-factory.build.plan_slice":
        if isinstance(doc.get("passed"), bool):
            attrs.append(("build.passed", doc["passed"]))
        if isinstance(doc.get("complexity_tier"), str) and doc["complexity_tier"].strip():
            attrs.append(("build.complexity_tier", doc["complexity_tier"].strip()))
        packet = doc.get("packet")
        if isinstance(packet, Mapping):
            if isinstance(packet.get("feature_id"), str) and packet["feature_id"].strip():
                attrs.append(("build.feature_id", packet["feature_id"].strip()))
            if isinstance(packet.get("feature_docs"), list):
                attrs.append(("build.feature_docs_count", len(packet["feature_docs"])))
            if isinstance(packet.get("decision_docs"), list):
                attrs.append(("build.decision_docs_count", len(packet["decision_docs"])))
            pending = packet.get("pending_learnings_count")
            if isinstance(pending, int) and not isinstance(pending, bool) and pending >= 0:
                attrs.append(("build.pending_learnings_count", pending))
            if isinstance(packet.get("has_active_autoplan_receipt"), bool):
                attrs.append(("build.has_autoplan_receipt", packet["has_active_autoplan_receipt"]))
            attrs.append(("build.learnings_nudge_shown", bool(packet.get("learnings_review_nudge"))))
        errors = doc.get("errors")
        if isinstance(errors, list):
            attrs.append(("build.error_count", len(errors)))

    elif span_name == "product-factory.build.implement":
        if subcommand in {"branch-guard", "firewall"}:
            attrs.append(("build.gate", subcommand))
        if isinstance(doc.get("passed"), bool):
            attrs.append(("build.passed", doc["passed"]))
        if isinstance(doc.get("phase"), str) and doc["phase"].strip():
            attrs.append(("build.tdd_phase", doc["phase"].strip()))
        errors = doc.get("errors")
        if isinstance(errors, list):
            attrs.append(("build.error_count", len(errors)))

    elif span_name == "product-factory.build.refactor":
        if isinstance(doc.get("passed"), bool):
            attrs.append(("refactor.passed", doc["passed"]))
        checked = doc.get("checked_files")
        if isinstance(checked, int) and not isinstance(checked, bool) and checked >= 0:
            attrs.append(("refactor.checked_files", checked))
        errors = doc.get("errors")
        if isinstance(errors, list):
            attrs.append(("refactor.error_count", len(errors)))

    elif span_name == "product-factory.standards.audit":
        if isinstance(doc.get("passed"), bool):
            attrs.append(("standards.passed", doc["passed"]))
        langs = doc.get("languages")
        if isinstance(langs, Mapping):
            attrs.append(("standards.languages", sorted(str(k) for k in langs)))
            attrs.append(("standards.violation_count", _count_audit_violations(langs)))

    elif span_name == "product-factory.standards.sync_comments":
        if isinstance(doc.get("passed"), bool):
            attrs.append(("standards.executable_ast_unchanged", doc["passed"]))
        if isinstance(doc.get("language"), str) and doc["language"].strip():
            attrs.append(("standards.comment_language", doc["language"].strip()))

    return tuple(attrs)
