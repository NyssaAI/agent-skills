"""Responsibility: Parse cross-plugin turn transcripts, scrub sensitive tokens, and build Langfuse-tagged OTLP/HTTP trace payloads.
Public interface:
+-- SessionTurnSummary
+-- SkillObservation
+-- TurnTranscriptAnalysis
+-- analyze_turn_transcript(transcript_path, skill_to_plugin)
+-- build_otlp_trace_payload(turn)
+-- infer_plugin_for_skill(skill_name, skill_to_plugin)
+-- parse_turn_transcript(transcript_path)
`-- redact_sensitive_text(value)
"""

from __future__ import annotations

from collections.abc import Mapping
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
_PLUGIN_SKILL_PATH_RE = re.compile(
    r"plugins(?:[\\/]+|[\\/]*)[\\/]([a-z0-9][a-z0-9_-]*)[\\/]+skills[\\/]+([a-z0-9][a-z0-9_-]*)(?:[\\/]|\"|'|\s|$)"
)
_PLUGIN_SUBAGENT_RE = re.compile(
    r"plugins[\\/]+([a-z0-9][a-z0-9_-]*)[\\/]+sub-agents[\\/]+([a-z0-9_-]+\.md)"
)
_SKILL_PATH_RE = re.compile(
    r"(?:^|[\\/\"'` ])skills[\\/]+([a-z0-9][a-z0-9_-]*)[\\/]+(?:SKILL\.md|references[\\/]|scripts[\\/]|assets[\\/])"
)
_KNOWN_SKILL_TOKEN_RE = re.compile(
    r"(?:skills[\\/]+|\"(?:skill|tool)\"\s*:\s*\")"
    r"(agent-package-manager|agent-telemetry|manage-file-operations|para-vault|write-like-me|"
    r"factory-(?:configure|spec|design|standards|build|qa|docs|learn|ship)|plugin-builder|langfuse)"
    r"(?:[\\/\"'` ]|$)"
)
_WORKFLOW_RE = re.compile(r"(workflow-[a-z0-9\-]+\.md)")
_SCRIPT_RE = re.compile(
    r"(?:skills[\\/]+[a-z0-9_-]+[\\/]+scripts[\\/]+|(?:^|[\\/\"'` ]))("
    r"validate_vault\.py|lint_style\.py|file_ops\.py|apm\.py|otel_traces\.py|"
    r"(?:configure|spec|design|standards|build|qa|qa_py|docs|publish|learn|ship)_cli\.(?:py|mjs)|"
    r"validate_docs\.mjs|codegraph-mcp\.mjs|waza_runner\.py|harness_sync\.py|migrate\.py"
    r")\b"
)
_ERROR_LINE_RE = re.compile(
    r"(?:Command exited with code [1-9]\d*|\"returncode\"\s*:\s*[1-9]\d*|"
    r"\"passed\"\s*:\s*false|Traceback \(most recent call last\):|"
    r"\"error_count\"\s*:\s*[1-9]\d*)"
)


@dataclass(frozen=True)
class SkillObservation:
    """Child tool, sub-agent, or CLI script observation within a session turn."""

    name: str
    kind: str
    status: str
    detail: str = ""


@dataclass(frozen=True)
class TurnTranscriptAnalysis:
    """Cross-plugin transcript extraction result for targeting rules and OTLP tagging."""

    plugins: tuple[str, ...]
    skills: tuple[str, ...]
    workflows: tuple[str, ...]
    observations: tuple[SkillObservation, ...]
    has_error: bool = False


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
    active_plugins: tuple[str, ...] = ()
    repo_name: str = ""
    has_error: bool = False


def infer_plugin_for_skill(skill_name: str, skill_to_plugin: Mapping[str, str] | None = None) -> str:
    """Resolve the owning plugin slug for a skill slug using installed plugin mappings and prefix rules."""
    if skill_to_plugin and skill_name in skill_to_plugin:
        return skill_to_plugin[skill_name]
    if skill_name.startswith("factory-"):
        return "product-factory"
    if skill_name in {"agent-package-manager", "agent-telemetry", "manage-file-operations", "para-vault", "write-like-me"}:
        return "agent-skills"
    if skill_name in {"plugin-builder", "langfuse"}:
        return skill_name
    return ""


def redact_sensitive_text(value: str) -> str:
    """Scrub bearer/basic credentials, Langfuse keys, and token assignments from telemetry strings."""
    cleaned = value
    for pat in _SECRET_PATTERNS:
        cleaned = pat.sub("[REDACTED]", cleaned)
    return cleaned


def analyze_turn_transcript(
    transcript_path: Path,
    *,
    skill_to_plugin: Mapping[str, str] | None = None,
) -> TurnTranscriptAnalysis:
    """Extract consulted plugins, skills, workflows, CLI scripts, and error signals from a JSONL transcript."""
    if not transcript_path.is_file():
        return TurnTranscriptAnalysis((), (), (), (), False)

    try:
        lines = transcript_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return TurnTranscriptAnalysis((), (), (), (), False)

    plugins: list[str] = []
    skills: list[str] = []
    workflows: list[str] = []
    observations: list[SkillObservation] = []
    has_error = False

    def _add_plugin(p_slug: str) -> None:
        if p_slug and p_slug not in plugins:
            plugins.append(p_slug)

    def _add_skill(s_slug: str) -> None:
        if s_slug and s_slug not in skills:
            skills.append(s_slug)
        owner = infer_plugin_for_skill(s_slug, skill_to_plugin)
        if owner:
            _add_plugin(owner)

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            continue
        norm_line = stripped.replace("\\\\", "/")
        if not has_error and _ERROR_LINE_RE.search(norm_line):
            has_error = True

        for psm in _PLUGIN_SKILL_PATH_RE.finditer(norm_line):
            _add_plugin(psm.group(1))
            _add_skill(psm.group(2))

        for sub_m in _PLUGIN_SUBAGENT_RE.finditer(norm_line):
            _add_plugin(sub_m.group(1))
            observations.append(
                SkillObservation(
                    name=sub_m.group(2),
                    kind="sub-agent",
                    status="invoked",
                    detail=redact_sensitive_text(stripped[:160]),
                )
            )

        for spm in _SKILL_PATH_RE.finditer(norm_line):
            _add_skill(spm.group(1))

        for ksm in _KNOWN_SKILL_TOKEN_RE.finditer(norm_line):
            _add_skill(ksm.group(1))

        for wm in _WORKFLOW_RE.finditer(norm_line):
            wf_name = wm.group(1)
            if wf_name not in workflows:
                workflows.append(wf_name)

        for scm in _SCRIPT_RE.finditer(norm_line):
            sc_name = scm.group(1)
            if sc_name.endswith(("_cli.py", "_cli.mjs")) or sc_name in {"validate_docs.mjs", "codegraph-mcp.mjs"}:
                _add_plugin("product-factory")
            elif sc_name in {"waza_runner.py", "harness_sync.py", "migrate.py"}:
                _add_plugin("plugin-builder")
            observations.append(
                SkillObservation(
                    name=sc_name,
                    kind="validator",
                    status="error" if _ERROR_LINE_RE.search(norm_line) else "invoked",
                    detail=redact_sensitive_text(stripped[:160]),
                )
            )

    return TurnTranscriptAnalysis(
        plugins=tuple(plugins),
        skills=tuple(skills),
        workflows=tuple(workflows),
        observations=tuple(observations),
        has_error=has_error,
    )


def parse_turn_transcript(
    transcript_path: Path,
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[SkillObservation, ...]]:
    """Extract consulted skills, workflow runbooks, and validator invocations from a JSONL transcript."""
    res = analyze_turn_transcript(transcript_path)
    return res.skills, res.workflows, res.observations


def _str_attr(key: str, val: str) -> dict[str, object]:
    return {"key": key, "value": {"stringValue": redact_sensitive_text(val)}}


def _bool_attr(key: str, val: bool) -> dict[str, object]:
    return {"key": key, "value": {"boolValue": val}}


def _array_str_attr(key: str, values: list[str]) -> dict[str, object]:
    return {
        "key": key,
        "value": {"arrayValue": {"values": [{"stringValue": redact_sensitive_text(v)} for v in values]}},
    }


def build_otlp_trace_payload(turn: SessionTurnSummary) -> dict[str, object]:
    """Build an OTLP/HTTP JSON ExportTraceServiceRequest correlated by session.id and tagged by plugin/skill/repo."""
    trace_id = hashlib.sha256(f"trace:{turn.session_id}".encode("utf-8")).hexdigest()[:32]
    parent_span_id = hashlib.sha256(f"span:{turn.session_id}:{turn.turn_id}".encode("utf-8")).hexdigest()[:16]
    now_ns = time.time_ns()

    resolved_plugins = list(turn.active_plugins)
    for sk in turn.active_skills:
        inferred = infer_plugin_for_skill(sk)
        if inferred and inferred not in resolved_plugins:
            resolved_plugins.append(inferred)
    primary_plugin = resolved_plugins[0] if resolved_plugins else "agent-skills"
    status_label = "error" if turn.has_error else "ok"

    tags: list[str] = [f"plugin:{p}" for p in resolved_plugins]
    tags.extend(f"skill:{s}" for s in turn.active_skills)
    if turn.repo_name:
        tags.append(f"repo:{turn.repo_name}")
    tags.append(f"host:{turn.host_name}")
    tags.append(f"status:{status_label}")

    parent_attrs: list[dict[str, object]] = [
        _str_attr("session.id", turn.session_id),
        _str_attr("langfuse.session.id", turn.session_id),
        _array_str_attr("langfuse.trace.tags", tags),
        _str_attr("agent_skills.turn_id", turn.turn_id),
        _str_attr("agent_skills.host", turn.host_name),
        _bool_attr("agent_skills.foundation_loaded", turn.foundation_loaded),
        _str_attr("agent_skills.active_plugins", ",".join(resolved_plugins)),
        _str_attr("agent_skills.active_skills", ",".join(turn.active_skills)),
        _str_attr("agent_skills.active_workflows", ",".join(turn.active_workflows)),
        _str_attr("agent_skills.status", status_label),
    ]
    if turn.repo_name:
        parent_attrs.append(_str_attr("repo.name", turn.repo_name))

    spans: list[dict[str, object]] = [
        {
            "traceId": trace_id,
            "spanId": parent_span_id,
            "name": f"{primary_plugin}.turn.{turn.turn_id}",
            "kind": 1,
            "startTimeUnixNano": str(now_ns - 1_000_000),
            "endTimeUnixNano": str(now_ns),
            "status": {"code": 2 if turn.has_error else 1},
            "attributes": parent_attrs,
        }
    ]

    for idx, obs in enumerate(turn.observations[:25]):
        child_id = hashlib.sha256(
            f"obs:{turn.session_id}:{turn.turn_id}:{idx}:{obs.name}".encode("utf-8")
        ).hexdigest()[:16]
        spans.append(
            {
                "traceId": trace_id,
                "spanId": child_id,
                "parentSpanId": parent_span_id,
                "name": f"{primary_plugin}.{obs.kind}.{obs.name}",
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
                        _str_attr("service.name", f"nyssa-ai.{primary_plugin}"),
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
