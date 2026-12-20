"""Responsibility: Parse turn transcripts, scrub sensitive tokens, and build Langfuse-compatible OTLP/HTTP trace payloads.
Public interface:
+-- SessionTurnSummary
+-- SkillObservation
+-- build_otlp_trace_payload(turn)
+-- parse_turn_transcript(transcript_path)
`-- redact_sensitive_text(value)
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import time

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._\-+/=]{8,}"),
    re.compile(r"\b(?:sk-lf|pk-lf|sk-ant|sk-proj)-[A-Za-z0-9_\-]{6,}\b"),
    re.compile(r"\bphc_[A-Za-z0-9_\-]{8,}\b"),
    re.compile(r"(?i)\b(api[_-]?key|secret|token|password)\s*[:=]\s*[^\s,;\"']{6,}"),
)
_SKILL_RE = re.compile(
    r"skills[\\/](agent-package-manager|agent-telemetry|manage-file-operations|para-vault|write-like-me)(?:[\\/]|$)"
)
_WORKFLOW_RE = re.compile(r"(workflow-[a-z0-9\-]+\.md)")
_VALIDATOR_RE = re.compile(r"(validate_vault\.py|lint_style\.py|file_ops\.py|apm\.py|otel_traces\.py)")


@dataclass(frozen=True)
class SkillObservation:
    """Child tool or validator observation within a session turn."""

    name: str
    kind: str
    status: str
    detail: str = ""


@dataclass(frozen=True)
class SessionTurnSummary:
    """Aggregated turn telemetry attributed to a single session."""

    session_id: str
    turn_id: str
    host_name: str
    foundation_loaded: bool
    active_skills: tuple[str, ...]
    active_workflows: tuple[str, ...]
    observations: tuple[SkillObservation, ...] = ()


def redact_sensitive_text(value: str) -> str:
    """Scrub bearer/basic credentials, Langfuse keys, and token assignments from telemetry strings."""
    cleaned = value
    for pat in _SECRET_PATTERNS:
        cleaned = pat.sub("[REDACTED]", cleaned)
    return cleaned


def parse_turn_transcript(
    transcript_path: Path,
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[SkillObservation, ...]]:
    """Extract consulted skills, workflow runbooks, and validator invocations from a JSONL transcript."""
    if not transcript_path.is_file():
        return (), (), ()
    skills: list[str] = []
    workflows: list[str] = []
    observations: list[SkillObservation] = []

    try:
        lines = transcript_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return (), (), ()

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            continue
        for sm in _SKILL_RE.finditer(stripped):
            skill_name = sm.group(1)
            if skill_name not in skills:
                skills.append(skill_name)
        for wm in _WORKFLOW_RE.finditer(stripped):
            wf_name = wm.group(1)
            if wf_name not in workflows:
                workflows.append(wf_name)
        for vm in _VALIDATOR_RE.finditer(stripped):
            val_name = vm.group(1)
            observations.append(
                SkillObservation(
                    name=val_name,
                    kind="validator",
                    status="invoked",
                    detail=redact_sensitive_text(stripped[:160]),
                )
            )
    return tuple(skills), tuple(workflows), tuple(observations)


def _str_attr(key: str, val: str) -> dict[str, object]:
    return {"key": key, "value": {"stringValue": redact_sensitive_text(val)}}


def _bool_attr(key: str, val: bool) -> dict[str, object]:
    return {"key": key, "value": {"boolValue": val}}


def build_otlp_trace_payload(turn: SessionTurnSummary) -> dict[str, object]:
    """Build an OTLP/HTTP JSON ExportTraceServiceRequest correlated by session.id for Langfuse."""
    trace_id = hashlib.sha256(f"trace:{turn.session_id}".encode("utf-8")).hexdigest()[:32]
    parent_span_id = hashlib.sha256(f"span:{turn.session_id}:{turn.turn_id}".encode("utf-8")).hexdigest()[:16]
    now_ns = time.time_ns()

    parent_attrs: list[dict[str, object]] = [
        _str_attr("session.id", turn.session_id),
        _str_attr("langfuse.session.id", turn.session_id),
        _str_attr("agent_skills.turn_id", turn.turn_id),
        _str_attr("agent_skills.host", turn.host_name),
        _bool_attr("agent_skills.foundation_loaded", turn.foundation_loaded),
        _str_attr("agent_skills.active_skills", ",".join(turn.active_skills)),
        _str_attr("agent_skills.active_workflows", ",".join(turn.active_workflows)),
    ]

    spans: list[dict[str, object]] = [
        {
            "traceId": trace_id,
            "spanId": parent_span_id,
            "name": f"agent-skills.turn.{turn.turn_id}",
            "kind": 1,
            "startTimeUnixNano": str(now_ns - 1_000_000),
            "endTimeUnixNano": str(now_ns),
            "attributes": parent_attrs,
        }
    ]

    for idx, obs in enumerate(turn.observations):
        child_id = hashlib.sha256(
            f"obs:{turn.session_id}:{turn.turn_id}:{idx}:{obs.name}".encode("utf-8")
        ).hexdigest()[:16]
        spans.append(
            {
                "traceId": trace_id,
                "spanId": child_id,
                "parentSpanId": parent_span_id,
                "name": f"agent-skills.{obs.kind}.{obs.name}",
                "kind": 1,
                "startTimeUnixNano": str(now_ns - 500_000),
                "endTimeUnixNano": str(now_ns),
                "attributes": [
                    _str_attr("session.id", turn.session_id),
                    _str_attr("observation.kind", obs.kind),
                    _str_attr("observation.status", obs.status),
                    _str_attr("observation.detail", obs.detail),
                ],
            }
        )

    return {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        _str_attr("service.name", "nyssa-ai.agent-skills"),
                        _str_attr("host.type", turn.host_name),
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {"name": "nyssa-ai.agent-skills.telemetry", "version": "1.0.0"},
                        "spans": spans,
                    }
                ],
            }
        ]
    }
