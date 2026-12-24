"""Responsibility: Parse plan-architect and plan-adversary JSON summary blocks into flat Langfuse admonition and SOLID telemetry attributes.
Public interface:
+-- extract_plan_span_attributes(obs_name, output_text)
`-- is_plan_subagent_name(obs_name)
"""

from __future__ import annotations

from collections.abc import Mapping
import json
import re

_JSON_FENCE_RE = re.compile(r"```json\s*(\{.*?\})\s*```", re.S | re.I)
_PLAN_SUBAGENT_RE = re.compile(r"plan[-_ ]?(?:architect|adversary)", re.I)


def is_plan_subagent_name(obs_name: str) -> bool:
    """Return True when an observation role or name belongs to plan-architect or plan-adversary."""
    return bool(obs_name and _PLAN_SUBAGENT_RE.search(obs_name))


def _load_summary_json(text: str) -> dict[str, object] | None:
    if not text:
        return None
    for match in reversed(list(_JSON_FENCE_RE.finditer(text))):
        try:
            loaded: object = json.loads(match.group(1))
            if isinstance(loaded, dict):
                return {str(k): v for k, v in loaded.items()}
        except json.JSONDecodeError:
            continue
    start_idx = text.find("{")
    if start_idx >= 0:
        try:
            loaded = json.loads(text[start_idx:].strip())
            if isinstance(loaded, dict):
                return {str(k): v for k, v in loaded.items()}
        except json.JSONDecodeError:
            pass
    return None


def _clean_str_list(raw: object) -> list[str]:
    if not isinstance(raw, list):
        return []
    seen: list[str] = []
    for item in raw:
        val = str(item).strip()
        if val and val not in seen:
            seen.append(val)
    return seen


def extract_plan_span_attributes(obs_name: str, output_text: str) -> tuple[tuple[str, object], ...]:
    """Extract flat, filterable plan and admonition compliance attributes from subagent JSON summaries."""
    if not is_plan_subagent_name(obs_name):
        return ()
    doc = _load_summary_json(output_text)
    if doc is None:
        return ()

    attrs: list[tuple[str, object]] = []
    if isinstance(doc.get("feature_id"), str) and doc["feature_id"].strip():
        attrs.append(("plan.feature_id", doc["feature_id"].strip()))
    if isinstance(doc.get("complexity_tier"), str) and doc["complexity_tier"].strip():
        attrs.append(("plan.complexity_tier", doc["complexity_tier"].strip()))
    if isinstance(doc.get("admonition_version"), str) and doc["admonition_version"].strip():
        attrs.append(("admonition.version", doc["admonition_version"].strip()))
    rules = _clean_str_list(doc.get("rules_applied"))
    if rules:
        attrs.append(("plan.rules_applied", rules))
    for src_key, dst_key in (
        ("stub_count", "plan.stub_count"),
        ("stub_violations_count", "plan.stub_violations_count"),
        ("file_budget_max_lines", "plan.file_budget_max_lines"),
        ("speculative_wrappers_rejected", "plan.speculative_wrappers_rejected"),
    ):
        val = doc.get(src_key)
        if isinstance(val, int) and not isinstance(val, bool) and val >= 0:
            attrs.append((dst_key, val))
    for src_key, dst_key in (
        ("disjoint_ownership", "plan.disjoint_ownership"),
        ("arch_log_verified", "plan.arch_log_verified"),
    ):
        if isinstance(doc.get(src_key), bool):
            attrs.append((dst_key, doc[src_key]))

    admonition_ids: list[str] = []
    counts = {"followed": 0, "overridden": 0, "ignored": 0, "spontaneous": 0}
    raw_decisions = doc.get("pattern_decisions")
    if isinstance(raw_decisions, list):
        for entry in raw_decisions:
            if not isinstance(entry, Mapping):
                continue
            status = str(entry.get("status") or "").strip().lower()
            if status in counts:
                counts[status] += 1
            adm_id = str(entry.get("admonition_id") or "").strip()
            if adm_id and adm_id not in admonition_ids:
                admonition_ids.append(adm_id)
        for status_key, count_val in counts.items():
            attrs.append((f"admonition.{status_key}_count", count_val))

    backfired = doc.get("triggered_by_admonition_count")
    has_backfired = isinstance(backfired, int) and not isinstance(backfired, bool) and backfired >= 0
    raw_rejected = doc.get("rejected_abstractions")
    if isinstance(raw_rejected, list):
        derived = 0
        for item in raw_rejected:
            if not isinstance(item, Mapping):
                continue
            if item.get("triggered_by_admonition") is True:
                derived += 1
            adm_id = str(item.get("admonition_id") or "").strip()
            if adm_id and adm_id not in admonition_ids:
                admonition_ids.append(adm_id)
        if not has_backfired:
            backfired = derived
            has_backfired = True
    if has_backfired:
        attrs.append(("admonition.backfired_count", int(backfired)))
    if admonition_ids:
        attrs.append(("admonition.ids", admonition_ids))
    return tuple(attrs)
