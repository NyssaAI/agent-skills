"""Responsibility: Parse cross-plugin turn transcripts, scrub sensitive tokens, and build Langfuse v4 debug-grade OTLP trace payloads.
Public interface:
+-- SessionTurnSummary
+-- SkillObservation
+-- TurnTranscriptAnalysis
+-- analyze_transcript_lines(lines)
+-- analyze_turn_transcript(transcript_path)
+-- build_otlp_trace_payload(turn)
+-- infer_observation_type(obs)
+-- infer_plugin_for_skill(skill_name, skill_to_plugin)
+-- parse_turn_transcript(transcript_path)
`-- redact_sensitive_text(value)
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import time

from telemetry.model_usage import build_exclusive_usage_json, canonicalize_langfuse_model
from telemetry.roi_attributes import is_tool_result_transcript_line
from telemetry.version_metadata import TELEMETRY_EMITTER_VERSION, TraceBaggageContext, build_trace_baggage, resolve_span_owner_plugin

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._\-+/=]{8,}"),
    re.compile(r"\b(?:sk-lf|pk-lf|sk-ant|sk-proj)-[A-Za-z0-9_\-]{6,}\b"),
    re.compile(r"\bphc_[A-Za-z0-9_\-]{8,}\b"),
    re.compile(r"(?i)\b(api[_-]?key|secret|token|password)\s*[:=]\s*[^\s,;\"']{6,}"),
)
_PLUGIN_SKILL_PATH_RE = re.compile(r"plugins(?:[\\/]+|[\\/]*)[\\/]([a-z0-9][a-z0-9_-]*)[\\/]+skills[\\/]+([a-z0-9][a-z0-9_-]*)(?:[\\/]|\"|'|\s|$)")
_PLUGIN_SUBAGENT_RE = re.compile(r"plugins[\\/]+([a-z0-9][a-z0-9_-]*)[\\/]+sub-agents[\\/]+([a-z0-9_-]+\.md)")
_SKILL_PATH_RE = re.compile(r"(?:^|[\\/\"'` ])skills[\\/]+([a-z0-9][a-z0-9_-]*)[\\/]+(?:SKILL\.md|references[\\/]|scripts[\\/]|assets[\\/])")
_KNOWN_SKILL_TOKEN_RE = re.compile(
    r"(?:skills[\\/]+|\"(?:skill|tool)\"\s*:\s*\")(agent-package-manager|agent-telemetry|manage-file-operations|manage-vault|para-vault|write-like-me|"
    r"factory-(?:configure|spec|design|standards|build|qa|docs|learn|ship)|plugin-builder|langfuse|migrate-to-langfuse)(?:[\\/\"'` ]|$)"
)
_WORKFLOW_RE = re.compile(r"(workflow-[a-z0-9\-]+\.md)")
_PF_CODEGRAPH_TOKEN_RE = re.compile(r"\b(?:product-factory_codegraph|codegraph_explore)\b")
_SCRIPT_RE = re.compile(
    r"(?:skills[\\/]+[a-z0-9_-]+[\\/]+scripts[\\/]+|(?:^|[\\/\"'` ]))(validate_vault\.py|lint_style\.py|file_ops\.py|triage_files\.py|apm\.py|otel_traces\.py|"
    r"(?:configure|spec|design|standards|build|qa|qa_py|docs|publish|learn|ship)_cli\.(?:py|mjs)|validate_docs\.(?:py|mjs)|codegraph[_-]mcp\.(?:py|mjs)|waza_runner\.py|harness_sync\.py|migrate\.py)\b"
)
_ERROR_LINE_RE = re.compile(r"(?:Command exited with code [1-9]\d*|\"returncode\"\s*:\s*[1-9]\d*|\"passed\"\s*:\s*false|Traceback \(most recent call last\):|\"error_count\"\s*:\s*[1-9]\d*)")


@dataclass(frozen=True)
class SkillObservation:
    """Child generation, subagent, tool, or validator observation within a session turn."""

    name: str
    kind: str
    status: str
    detail: str = ""
    obs_type: str = ""
    input_text: str = ""
    output_text: str = ""
    model_name: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    start_ns: int = 0
    end_ns: int = 0
    nav_category: str = ""
    asset_kind: str = ""
    asset_path: str = ""
    cli_outcome: str = ""
    codegraph_provider: str = ""
    match_count: int = -1
    extra_attrs: tuple[tuple[str, object], ...] = ()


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
    """Aggregated turn telemetry attributed to a single session with Langfuse v4 debug context."""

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
    start_ns: int = 0
    end_ns: int = 0
    trace_name: str = ""
    input_text: str = ""
    output_text: str = ""
    model_name: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    capture_detail: str = "debug"
    cache_read_tokens: int = 0
    cited_rule_ids: tuple[str, ...] = ()
    session_plugins: tuple[str, ...] = ()
    user_home: Path | None = None
    repo_root: Path | None = None
    min_obs_index: int = 0


def infer_observation_type(obs: SkillObservation) -> str:
    """Map an observation to its specific Langfuse v4 observation type (generation, agent, tool, span)."""
    if (explicit := obs.obs_type.strip().lower()) in {"generation", "agent", "tool", "retriever", "evaluator", "guardrail", "event", "span"}:
        return explicit
    k = obs.kind.strip().lower()
    if k in {"sub-agent", "subagent", "agent"}:
        return "agent"
    return "generation" if k in {"generation", "llm", "model"} else ("tool" if k in {"validator", "tool", "command", "script", "mcp"} else "span")


def infer_plugin_for_skill(skill_name: str, skill_to_plugin: Mapping[str, str] | None = None) -> str:
    """Resolve the owning plugin slug for a skill slug using installed plugin mappings and prefix rules."""
    if skill_to_plugin and skill_name in skill_to_plugin:
        return skill_to_plugin[skill_name]
    if skill_name.startswith("factory-"):
        return "product-factory"
    if skill_name in {"agent-package-manager", "agent-telemetry", "manage-file-operations", "manage-vault", "para-vault", "write-like-me"}:
        return "agent-skills"
    if skill_name in {"langfuse", "migrate-to-langfuse"}:
        return "langfuse"
    return "plugin-builder" if skill_name == "plugin-builder" else ""


def redact_sensitive_text(value: str) -> str:
    """Scrub bearer/basic credentials, Langfuse keys, and token assignments from telemetry strings."""
    cleaned = value
    for pat in _SECRET_PATTERNS:
        cleaned = pat.sub("[REDACTED]", cleaned)
    return cleaned


def analyze_transcript_lines(lines: Sequence[str], *, skill_to_plugin: Mapping[str, str] | None = None) -> TurnTranscriptAnalysis:
    """Extract consulted plugins, skills, workflows, CLI scripts, and error signals from transcript JSONL lines."""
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
        if owner := infer_plugin_for_skill(s_slug, skill_to_plugin):
            _add_plugin(owner)

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            continue
        norm_line = stripped.replace("\\\\", "/")
        line_err = bool(_ERROR_LINE_RE.search(norm_line))
        has_error = has_error or line_err
        if _PF_CODEGRAPH_TOKEN_RE.search(norm_line):
            _add_plugin("product-factory")
        for psm in _PLUGIN_SKILL_PATH_RE.finditer(norm_line):
            _add_plugin(psm.group(1))
            _add_skill(psm.group(2))
        for sub_m in _PLUGIN_SUBAGENT_RE.finditer(norm_line):
            _add_plugin(sub_m.group(1))
            observations.append(SkillObservation(name=sub_m.group(2), kind="sub-agent", status="invoked", detail=redact_sensitive_text(stripped[:200]), obs_type="agent"))
        for spm in _SKILL_PATH_RE.finditer(norm_line):
            _add_skill(spm.group(1))
        for ksm in _KNOWN_SKILL_TOKEN_RE.finditer(norm_line):
            _add_skill(ksm.group(1))
        if not is_tool_result_transcript_line(stripped):
            for wm in _WORKFLOW_RE.finditer(norm_line):
                if wm.group(1) not in workflows:
                    workflows.append(wm.group(1))
        for scm in _SCRIPT_RE.finditer(norm_line):
            sc_name = scm.group(1)
            if sc_name.endswith(("_cli.py", "_cli.mjs")) or sc_name in {"validate_docs.py", "validate_docs.mjs", "codegraph_mcp.py", "codegraph-mcp.mjs"}:
                _add_plugin("product-factory")
            elif sc_name in {"waza_runner.py", "harness_sync.py", "migrate.py"}:
                _add_plugin("plugin-builder")
            observations.append(SkillObservation(name=sc_name, kind="validator", status="error" if line_err else "invoked", detail=redact_sensitive_text(stripped[:200]), obs_type="tool", output_text=redact_sensitive_text(stripped[:320]) if line_err else ""))
    return TurnTranscriptAnalysis(tuple(plugins), tuple(skills), tuple(workflows), tuple(observations), has_error)


def analyze_turn_transcript(transcript_path: Path, *, skill_to_plugin: Mapping[str, str] | None = None) -> TurnTranscriptAnalysis:
    """Extract consulted plugins, skills, workflows, CLI scripts, and error signals from a JSONL transcript."""
    if not transcript_path.is_file():
        return TurnTranscriptAnalysis((), (), (), (), False)
    try:
        lines = transcript_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return TurnTranscriptAnalysis((), (), (), (), False)
    return analyze_transcript_lines(lines, skill_to_plugin=skill_to_plugin)


def parse_turn_transcript(transcript_path: Path) -> tuple[tuple[str, ...], tuple[str, ...], tuple[SkillObservation, ...]]:
    """Extract consulted skills, workflow runbooks, and validator invocations from a JSONL transcript."""
    res = analyze_turn_transcript(transcript_path)
    return res.skills, res.workflows, res.observations


def _str_attr(key: str, val: str) -> dict[str, object]:
    return {"key": key, "value": {"stringValue": redact_sensitive_text(val)}}
def _int_attr(key: str, val: int) -> dict[str, object]:
    return {"key": key, "value": {"intValue": str(val)}}
def _bool_attr(key: str, val: bool) -> dict[str, object]:
    return {"key": key, "value": {"boolValue": val}}
def _array_str_attr(key: str, values: list[str]) -> dict[str, object]:
    return {"key": key, "value": {"arrayValue": {"values": [{"stringValue": redact_sensitive_text(v)} for v in values]}}}


def _baggage_span_attrs(baggage: TraceBaggageContext, owner_plugin: str, session_id: str, tags: list[str]) -> list[dict[str, object]]:
    owner_ver = f"{owner_plugin}@{baggage.versions.get(owner_plugin, 'unknown')}"
    attrs: list[dict[str, object]] = [
        _str_attr("session.id", session_id), _str_attr("langfuse.session.id", session_id),
        _str_attr("langfuse.trace.name", baggage.trace_name), _str_attr("langfuse.environment", "coding-harness"),
        _str_attr("langfuse.version", owner_ver), _str_attr("langfuse.release", baggage.release),
        _array_str_attr("langfuse.trace.tags", tags),
    ]
    attrs.extend(_str_attr(f"langfuse.trace.metadata.{mk}", mv) for mk, mv in baggage.metadata_entries)
    return attrs


def build_otlp_trace_payload(turn: SessionTurnSummary) -> dict[str, object]:
    """Build a Langfuse v4 OTLP/HTTP trace batch preserving timestamps, observation types, and redacted debug I/O."""
    trace_id = hashlib.sha256(f"trace:{turn.session_id}:{turn.turn_id}".encode("utf-8")).hexdigest()[:32]
    parent_span_id = hashlib.sha256(f"span:{turn.session_id}:{turn.turn_id}".encode("utf-8")).hexdigest()[:16]
    end_ns = turn.end_ns if turn.end_ns > 0 else time.time_ns()
    start_ns = turn.start_ns if (0 < turn.start_ns <= end_ns) else max(1, end_ns - 1_000_000)
    if end_ns <= start_ns:
        end_ns = start_ns + 1_000_000

    resolved_plugins = list(turn.active_plugins)
    for sk in turn.active_skills:
        if (inf := infer_plugin_for_skill(sk)) and inf not in resolved_plugins:
            resolved_plugins.append(inf)
    primary_plugin = resolved_plugins[0] if resolved_plugins else "agent-skills"
    lead_target = turn.active_skills[0] if turn.active_skills else (turn.repo_name or primary_plugin)
    trace_name = turn.trace_name.strip() or f"{turn.host_name}:{lead_target}:{turn.turn_id}"
    status_label = "error" if turn.has_error else "ok"
    debug_io = turn.capture_detail != "metadata-only"
    all_active = list(dict.fromkeys([*turn.session_plugins, *resolved_plugins]))
    baggage = build_trace_baggage(
        trace_name=trace_name, host_name=turn.host_name, primary_plugin=primary_plugin, active_plugins=all_active,
        foundation_loaded=turn.foundation_loaded, user_home=turn.user_home, repo_root=turn.repo_root,
    )
    gen_tok = sum(o.input_tokens + o.output_tokens + o.cache_read_tokens + o.cache_write_tokens for o in turn.observations if infer_observation_type(o) == "generation")
    turn_total_tok = gen_tok or (turn.input_tokens + turn.output_tokens + turn.cache_read_tokens)

    tags = [*(f"plugin:{p}" for p in resolved_plugins), *(f"skill:{s}" for s in turn.active_skills)]
    if turn.repo_name:
        tags.append(f"repo:{turn.repo_name}")
    tags.extend([f"host:{turn.host_name}", f"status:{status_label}"])

    parent_attrs: list[dict[str, object]] = [
        *_baggage_span_attrs(baggage, primary_plugin, turn.session_id, tags),
        _str_attr("langfuse.observation.type", "agent" if turn.observations else "span"),
        _str_attr("agent_skills.turn_id", turn.turn_id), _str_attr("agent_skills.host", turn.host_name),
        _bool_attr("agent_skills.foundation_loaded", turn.foundation_loaded),
        _str_attr("agent_skills.active_plugins", ",".join(resolved_plugins)),
        _str_attr("agent_skills.active_skills", ",".join(turn.active_skills)),
        _str_attr("agent_skills.active_workflows", ",".join(turn.active_workflows)),
        _str_attr("agent_skills.status", status_label), _str_attr("agent_skills.capture_detail", turn.capture_detail),
        _int_attr("agent_skills.turn_total_tokens", turn_total_tok),
    ]
    if turn.repo_name:
        parent_attrs.append(_str_attr("repo.name", turn.repo_name))
    if turn.model_name:
        canon_root_model, _ = canonicalize_langfuse_model(turn.model_name)
        parent_attrs.append(_str_attr("gen_ai.request.model", canon_root_model))
    if turn.cited_rule_ids:
        parent_attrs.append(_array_str_attr("cited_rule_ids", list(turn.cited_rule_ids)))
    if debug_io and turn.input_text:
        parent_attrs.extend([_str_attr("langfuse.trace.input", turn.input_text), _str_attr("langfuse.observation.input", turn.input_text)])
    if debug_io and turn.output_text:
        parent_attrs.extend([_str_attr("langfuse.trace.output", turn.output_text), _str_attr("langfuse.observation.output", turn.output_text)])

    spans: list[dict[str, object]] = [{"traceId": trace_id, "spanId": parent_span_id, "name": trace_name, "kind": 1, "startTimeUnixNano": str(start_ns), "endTimeUnixNano": str(end_ns), "status": {"code": 2 if turn.has_error else 1}, "attributes": parent_attrs}]
    non_gen_seen, selected_obs = 0, []
    for candidate in turn.observations:
        is_gen_or_agent = infer_observation_type(candidate) in {"generation", "agent"}
        if is_gen_or_agent or non_gen_seen < 200:
            selected_obs.append(candidate)
            non_gen_seen += 0 if is_gen_or_agent else 1
    for idx, obs in enumerate(selected_obs):
        if idx < turn.min_obs_index:
            continue
        child_id = hashlib.sha256(f"obs:{turn.session_id}:{turn.turn_id}:{idx}:{obs.name}".encode("utf-8")).hexdigest()[:16]
        obs_type = infer_observation_type(obs)
        c_end = obs.end_ns if obs.end_ns > 0 else end_ns
        c_start = obs.start_ns if (0 < obs.start_ns <= c_end) else max(start_ns, c_end - 500_000)
        if c_end <= c_start:
            c_end = c_start + 1_000_000
        is_err = obs.status.lower() in {"error", "failed"}
        owner_plugin = resolve_span_owner_plugin(obs.name, obs.input_text, obs.detail, obs.asset_path, primary_plugin, baggage.versions.keys())
        c_attrs = [
            *_baggage_span_attrs(baggage, owner_plugin, turn.session_id, tags),
            _str_attr("langfuse.observation.type", obs_type),
            _str_attr("observation.kind", obs.kind), _str_attr("observation.status", obs.status),
        ]
        for str_k, str_v in (("codegraph.provider", obs.codegraph_provider), ("nav.category", obs.nav_category), ("factory.asset_kind", obs.asset_kind), ("factory.asset_path", obs.asset_path), ("cli.outcome", obs.cli_outcome)):
            if str_v:
                c_attrs.append(_str_attr(str_k, str_v))
        if obs.match_count >= 0:
            c_attrs.append(_int_attr("codegraph.match_count", obs.match_count))
        for attr_key, attr_val in obs.extra_attrs:
            if isinstance(attr_val, bool):
                c_attrs.append(_bool_attr(attr_key, attr_val))
            elif isinstance(attr_val, int):
                c_attrs.append(_int_attr(attr_key, attr_val))
            elif isinstance(attr_val, list):
                c_attrs.append(_array_str_attr(attr_key, [str(v) for v in attr_val]))
            elif isinstance(attr_val, str) and attr_val:
                c_attrs.append(_str_attr(attr_key, attr_val))
        if obs.model_name:
            canon_model, model_params = canonicalize_langfuse_model(obs.model_name)
            c_attrs.append(_str_attr("gen_ai.request.model", canon_model))
            if model_params:
                c_attrs.append(_str_attr("langfuse.observation.model.parameters", json.dumps(model_params, separators=(",", ":"))))
        usage_json = build_exclusive_usage_json(obs.input_tokens, obs.output_tokens, obs.cache_read_tokens, obs.cache_write_tokens)
        if usage_json:
            c_attrs.append(_str_attr("langfuse.observation.usage_details", usage_json))
        if debug_io:
            if obs.input_text or obs.detail:
                c_attrs.append(_str_attr("langfuse.observation.input", obs.input_text or obs.detail))
            if obs.output_text or (obs.detail if is_err else ""):
                c_attrs.append(_str_attr("langfuse.observation.output", obs.output_text or obs.detail))
            if obs.detail:
                c_attrs.append(_str_attr("observation.detail", obs.detail))
        known_prefixes = ("product-factory.", "agent-skills.", "plugin-builder.", "vps-operations.", "langfuse.", f"{owner_plugin}.", f"{primary_plugin}.")
        is_canonical = obs_type == "agent" or obs.name.startswith(known_prefixes)
        span_name = obs.name if is_canonical else f"{owner_plugin}.{obs_type}.{obs.name}"
        if obs_type != "agent" and "." in span_name:
            lead_prefix, rest_name = span_name.split(".", 1)
            if lead_prefix != owner_plugin and f"{lead_prefix}." in known_prefixes:
                span_name = f"{owner_plugin}.{rest_name}"
        spans.append({"traceId": trace_id, "spanId": child_id, "parentSpanId": parent_span_id, "name": span_name, "kind": 1, "startTimeUnixNano": str(c_start), "endTimeUnixNano": str(c_end), "status": {"code": 2 if is_err else 1}, "attributes": c_attrs})

    return {"resourceSpans": [{"resource": {"attributes": [_str_attr("service.name", f"nyssa-ai.{primary_plugin}"), _str_attr("host.type", turn.host_name)]}, "scopeSpans": [{"scope": {"name": "nyssa-ai.agent-skills.telemetry", "version": TELEMETRY_EMITTER_VERSION}, "spans": spans}]}]}
