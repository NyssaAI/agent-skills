"""Responsibility: Build and pair structured tool, retriever, and subagent SkillObservation spans from host JSONL records.
Public interface:
+-- build_single_tool_obs(obj, ts_ns)
+-- extract_tool_or_agent_obs(obj, ts_ns)
`-- pair_generic_tool_result(obs_list, parsed, text_val, ts_ns)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
import json
import re

from telemetry.job_attributes import (
    detect_coding_job,
    extract_coding_job_attributes,
    is_coding_job_span_name,
    is_expected_coding_job_non_zero_exit,
)
from telemetry.model_usage import extract_tool_window_ns
from telemetry.plan_attributes import extract_plan_span_attributes, is_plan_subagent_name
from telemetry.roi_attributes import (
    classify_asset,
    classify_cli_outcome,
    classify_navigation,
    classify_observation_type,
    resolve_effective_tool,
)
from telemetry.span_payload import SkillObservation, redact_sensitive_text

_EXIT_CODE_RE = re.compile(r"Command exited with code (\d+)")
_MCP_ERROR_RE = re.compile(
    r"Encountered error in step execution|\"isError\"\s*:\s*true|\"is_error\"\s*:\s*true|Traceback \(most recent call last\):"
)
_CG_FOUND_SYMBOLS_RE = re.compile(r"Found\s+(\d+)\s+symbols?", re.I)


def _is_mcp_or_runtime_error(text: str) -> bool:
    return bool(text and _MCP_ERROR_RE.search(text))


def _extract_codegraph_metadata(tool_name: str, text_val: str) -> tuple[str, int]:
    if "codegraph" not in tool_name.lower() or not text_val:
        return "", -1
    stripped = text_val.strip()
    start_idx = stripped.find("{")
    if start_idx >= 0:
        try:
            doc: object = json.loads(stripped[start_idx:])
            if isinstance(doc, Mapping):
                provider = str(doc.get("provider") or "").strip()
                matches = doc.get("matches")
                count = len(matches) if isinstance(matches, list) else -1
                if provider or count >= 0:
                    return provider, count
        except json.JSONDecodeError:
            pass
    for fallback_slug in ("node-sqlite-fallback", "python-sqlite-fallback"):
        if fallback_slug in stripped:
            return fallback_slug, 0 if '"matches": []' in stripped else -1
    found_m = _CG_FOUND_SYMBOLS_RE.search(stripped)
    if found_m or "Blast radius" in stripped or "**Exploration:" in stripped:
        return "@colbymchenry/codegraph", int(found_m.group(1)) if found_m else -1
    return "", -1


def _normalize_tool_args(args_val: object) -> object:
    if not isinstance(args_val, Mapping):
        return args_val
    cleaned: dict[str, object] = {}
    for k, v in args_val.items():
        if isinstance(v, str):
            s = v.strip()
            if s and ((s[0] == '"' and s[-1] == '"') or s[0] in "[{" or s in {"true", "false", "null"} or s.lstrip("-").isdigit()):
                try:
                    cleaned[str(k)] = json.loads(s)
                    continue
                except json.JSONDecodeError:
                    pass
        cleaned[str(k)] = v
    return cleaned


def build_single_tool_obs(obj: Mapping[str, object], ts_ns: int) -> SkillObservation | None:
    """Construct a SkillObservation for a tool call, retriever read, or subagent invocation record."""
    raw_name = str(obj.get("tool_name") or obj.get("toolName") or obj.get("name") or obj.get("tool") or "").strip()
    args_val = _normalize_tool_args(obj.get("arguments") or obj.get("args") or obj.get("input") or obj.get("parameters"))
    res_val = obj.get("output") or obj.get("result") or obj.get("response")
    t_name, target_hint = resolve_effective_tool(raw_name, args_val)

    if t_name == "invoke_subagent" or (isinstance(args_val, Mapping) and ("TypeName" in args_val or "subagent_type" in args_val)):
        role = str(args_val.get("Role") or args_val.get("TypeName") or args_val.get("subagent_type") or "subagent").strip() if isinstance(args_val, Mapping) else "subagent"
        prompt = str(args_val.get("Prompt") or args_val.get("prompt") or "")[:800] if isinstance(args_val, Mapping) else ""
        res_text = str(res_val or "")
        red_role = redact_sensitive_text(role or "subagent")
        return SkillObservation(
            name=red_role,
            kind="sub-agent",
            status="invoked",
            obs_type="agent",
            input_text=redact_sensitive_text(prompt),
            output_text=redact_sensitive_text(res_text[:600]),
            start_ns=ts_ns,
            end_ns=ts_ns,
            asset_kind="subagent",
            asset_path=red_role,
            extra_attrs=extract_plan_span_attributes(red_role, res_text),
        )

    if t_name and (args_val is not None or res_val is not None or obj.get("type") in {"tool_use", "tool_call", "function_call"}):
        full_args_str = json.dumps(args_val, ensure_ascii=False) if isinstance(args_val, (Mapping, list)) else str(args_val or "")
        full_res_str = json.dumps(res_val, ensure_ascii=False) if isinstance(res_val, (Mapping, list)) else str(res_val or "")
        args_str, res_str = full_args_str[:900], full_res_str[:900]
        exit_m = _EXIT_CODE_RE.search(full_res_str)
        raw_exit = obj.get("exit_code")
        failed = (
            (isinstance(raw_exit, int) and raw_exit != 0)
            or (exit_m is not None and exit_m.group(1) != "0")
            or bool(obj.get("is_error") or obj.get("isError"))
            or _is_mcp_or_runtime_error(full_res_str)
        )
        cg_provider, cg_matches = _extract_codegraph_metadata(t_name, full_res_str)
        obs_type = classify_observation_type(t_name)
        a_kind, a_path = classify_asset(target_hint or args_str)
        job_span = detect_coding_job(t_name, target_hint or full_args_str)
        if failed and job_span and is_expected_coding_job_non_zero_exit(job_span, target_hint or full_args_str, full_res_str):
            failed = False
        t_start, t_end = extract_tool_window_ns(full_res_str, ts_ns, ts_ns)
        return SkillObservation(
            name=job_span or redact_sensitive_text(t_name),
            kind="retriever" if obs_type == "retriever" else "tool",
            status="error" if failed else "completed",
            detail=redact_sensitive_text((res_str if failed else (target_hint or args_str))[:220]),
            obs_type=obs_type,
            input_text=redact_sensitive_text(args_str),
            output_text=redact_sensitive_text(res_str),
            start_ns=t_start,
            end_ns=t_end,
            nav_category=classify_navigation(t_name),
            asset_kind=a_kind,
            asset_path=redact_sensitive_text(a_path),
            cli_outcome=classify_cli_outcome(t_name, failed=failed),
            codegraph_provider=cg_provider,
            match_count=cg_matches,
            extra_attrs=extract_coding_job_attributes(job_span, target_hint or full_args_str, full_res_str) if job_span else (),
        )
    return None


def extract_tool_or_agent_obs(obj: Mapping[str, object], ts_ns: int) -> list[SkillObservation]:
    """Extract nested tool_calls and direct tool/subagent observations from a transcript JSONL object."""
    out: list[SkillObservation] = []
    nested_calls = obj.get("tool_calls")
    if isinstance(nested_calls, list):
        for call in nested_calls:
            if isinstance(call, Mapping):
                built = build_single_tool_obs(call, ts_ns)
                if built is not None:
                    out.append(built)
    direct = build_single_tool_obs(obj, ts_ns)
    if direct is not None:
        out.append(direct)
    return out


def pair_generic_tool_result(
    obs_list: list[SkillObservation],
    parsed: Mapping[str, object],
    text_val: str,
    ts_ns: int,
) -> int:
    """Attach Antigravity GENERIC tool output, failure status, and Created/Completed timestamps to the latest unpaired span."""
    t_start, t_end = extract_tool_window_ns(text_val, ts_ns, ts_ns)
    raw_exit = parsed.get("exit_code")
    exit_m = _EXIT_CODE_RE.search(text_val)
    if not obs_list or not (isinstance(raw_exit, int) or exit_m is not None or bool(text_val)):
        return t_end
    for idx, prev in enumerate(obs_list):
        if (prev.obs_type in {"tool", "retriever"} or is_plan_subagent_name(prev.name)) and not prev.output_text:
            failed = (
                (isinstance(raw_exit, int) and raw_exit != 0)
                or (exit_m is not None and exit_m.group(1) != "0")
                or bool(parsed.get("isError") or parsed.get("is_error"))
                or _is_mcp_or_runtime_error(text_val)
            )
            if failed and is_coding_job_span_name(prev.name) and is_expected_coding_job_non_zero_exit(prev.name, prev.input_text, text_val):
                failed = False
            cg_provider, cg_matches = _extract_codegraph_metadata(prev.name, text_val)
            paired_attrs = (
                extract_coding_job_attributes(prev.name, prev.input_text, text_val)
                if is_coding_job_span_name(prev.name)
                else extract_plan_span_attributes(prev.name, text_val)
            )
            eff_start = t_start if t_start > 0 else prev.start_ns
            eff_end = max(eff_start, t_end if t_end > 0 else prev.end_ns)
            obs_list[idx] = replace(
                prev,
                status="error" if failed else prev.status,
                output_text=redact_sensitive_text(text_val[:900]),
                start_ns=eff_start,
                end_ns=eff_end,
                cli_outcome=classify_cli_outcome(prev.name, failed=failed) or prev.cli_outcome,
                codegraph_provider=cg_provider or prev.codegraph_provider,
                match_count=cg_matches if cg_matches >= 0 else prev.match_count,
                extra_attrs=paired_attrs or prev.extra_attrs,
            )
            return eff_end
    return t_end
