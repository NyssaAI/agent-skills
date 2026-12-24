"""Responsibility: Parse host JSONL session transcripts into timestamped, secret-redacted debug turns with generation, agent, and tool spans.
Public interface:
+-- ParsedTranscriptTurn
+-- parse_iso_or_epoch_ns(raw_ts)
`-- parse_transcript_turns(transcript_path, host_slug, skill_map)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from telemetry.job_attributes import detect_coding_job, extract_coding_job_attributes, is_coding_job_span_name
from telemetry.plan_attributes import extract_plan_span_attributes, is_plan_subagent_name
from telemetry.roi_attributes import (
    classify_asset,
    classify_cli_outcome,
    classify_navigation,
    classify_observation_type,
    extract_cited_rule_ids,
    resolve_effective_tool,
)
from telemetry.span_payload import SkillObservation, analyze_transcript_lines, analyze_turn_transcript, redact_sensitive_text

_USER_REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.S)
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
    if "node-sqlite-fallback" in stripped:
        return "node-sqlite-fallback", 0 if '"matches": []' in stripped else -1
    if "python-sqlite-fallback" in stripped:
        return "python-sqlite-fallback", 0 if '"matches": []' in stripped else -1
    found_m = _CG_FOUND_SYMBOLS_RE.search(stripped)
    if found_m or "Blast radius" in stripped or "**Exploration:" in stripped:
        return "@colbymchenry/codegraph", int(found_m.group(1)) if found_m else -1
    return "", -1


@dataclass(frozen=True)
class ParsedTranscriptTurn:
    """Single structured coding-harness turn extracted from a local JSONL session transcript."""

    session_id: str
    turn_id: str
    host_slug: str
    start_ns: int
    end_ns: int
    user_input: str
    assistant_output: str
    model_name: str
    input_tokens: int
    output_tokens: int
    plugins: tuple[str, ...]
    skills: tuple[str, ...]
    workflows: tuple[str, ...]
    observations: tuple[SkillObservation, ...]
    has_error: bool
    cache_read_tokens: int = 0
    cited_rule_ids: tuple[str, ...] = ()


def parse_iso_or_epoch_ns(raw_ts: object) -> int:
    """Convert an ISO-8601 string or seconds/milliseconds/nanoseconds epoch number to Unix nanoseconds."""
    if isinstance(raw_ts, (int, float)) and raw_ts > 0:
        val = float(raw_ts)
        if val > 1e17:
            return int(val)
        if val > 1e14:
            return int(val * 1_000)
        return int(val * 1_000_000) if val > 1e11 else int(val * 1_000_000_000)
    if isinstance(raw_ts, str) and raw_ts.strip():
        txt = raw_ts.strip()
        if txt.isdigit():
            return parse_iso_or_epoch_ns(int(txt))
        iso_txt = txt[:-1] + "+00:00" if txt.endswith("Z") else txt
        try:
            dt = datetime.fromisoformat(iso_txt)
            return int((dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)).timestamp() * 1_000_000_000)
        except ValueError:
            return 0
    return 0


def _clean_user_prompt(raw: str) -> str:
    m = _USER_REQ_RE.search(raw)
    body = m.group(1).strip() if m else raw.strip()
    if ("<SYSTEM_MESSAGE>" in body or "<CONTEXT_SUMMARY>" in body) and not m:
        return ""
    return redact_sensitive_text(body[:1800])


def _extract_text_from_content(content: object) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [item if isinstance(item, str) else str(item["text"]) for item in content if isinstance(item, str) or (isinstance(item, dict) and isinstance(item.get("text"), str))]
        return "\n".join(p.strip() for p in parts if p.strip())
    return ""


def _extract_usage(obj: Mapping[str, object]) -> tuple[str, int, int, int]:
    model = next((str(obj[mk]).strip() for mk in ("model", "modelId", "model_name") if isinstance(obj.get(mk), str) and str(obj[mk]).strip()), "")
    usage = obj.get("usage") if isinstance(obj.get("usage"), Mapping) else (obj.get("token_usage") if isinstance(obj.get("token_usage"), Mapping) else obj)
    assert isinstance(usage, Mapping)
    raw_in = usage.get("input_tokens") or usage.get("prompt_tokens") or usage.get("inputTokens") or 0
    raw_out = usage.get("output_tokens") or usage.get("completion_tokens") or usage.get("outputTokens") or 0
    raw_cache = usage.get("cache_read_input_tokens") or usage.get("cacheReadInputTokens") or 0
    return (
        model,
        max(0, int(raw_in)) if isinstance(raw_in, (int, float)) else 0,
        max(0, int(raw_out)) if isinstance(raw_out, (int, float)) else 0,
        max(0, int(raw_cache)) if isinstance(raw_cache, (int, float)) else 0,
    )


def _extract_timestamp_ns(obj: Mapping[str, object]) -> int:
    for tk in ("timestamp", "created_at", "createdAt", "startTime", "time", "ts"):
        ns = parse_iso_or_epoch_ns(obj.get(tk))
        if ns > 0:
            return ns
    return 0


def _build_single_tool_obs(obj: Mapping[str, object], ts_ns: int) -> SkillObservation | None:
    raw_name = str(obj.get("tool_name") or obj.get("toolName") or obj.get("name") or obj.get("tool") or "").strip()
    args_val = obj.get("arguments") or obj.get("args") or obj.get("input") or obj.get("parameters")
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
        args_str = full_args_str[:900]
        res_str = full_res_str[:900]
        exit_m = _EXIT_CODE_RE.search(full_res_str)
        raw_exit = obj.get("exit_code")
        failed = (
            (isinstance(raw_exit, int) and raw_exit != 0)
            or (exit_m is not None and exit_m.group(1) != "0")
            or bool(obj.get("is_error"))
            or bool(obj.get("isError"))
            or _is_mcp_or_runtime_error(full_res_str)
        )
        cg_provider, cg_matches = _extract_codegraph_metadata(t_name, full_res_str)
        obs_type = classify_observation_type(t_name)
        a_kind, a_path = classify_asset(target_hint or args_str)
        job_span = detect_coding_job(t_name, target_hint or full_args_str)
        eff_name = job_span or redact_sensitive_text(t_name)
        job_attrs = extract_coding_job_attributes(job_span, target_hint or full_args_str, full_res_str) if job_span else ()
        return SkillObservation(
            name=eff_name,
            kind="retriever" if obs_type == "retriever" else "tool",
            status="error" if failed else "completed",
            detail=redact_sensitive_text((res_str if failed else (target_hint or args_str))[:220]),
            obs_type=obs_type,
            input_text=redact_sensitive_text(args_str),
            output_text=redact_sensitive_text(res_str),
            start_ns=ts_ns,
            end_ns=ts_ns,
            nav_category=classify_navigation(t_name),
            asset_kind=a_kind,
            asset_path=redact_sensitive_text(a_path),
            cli_outcome=classify_cli_outcome(t_name, failed=failed),
            codegraph_provider=cg_provider,
            match_count=cg_matches,
            extra_attrs=job_attrs,
        )
    return None


def _extract_tool_or_agent_obs(obj: Mapping[str, object], ts_ns: int) -> list[SkillObservation]:
    out: list[SkillObservation] = []
    nested_calls = obj.get("tool_calls")
    if isinstance(nested_calls, list):
        for call in nested_calls:
            if isinstance(call, Mapping):
                built = _build_single_tool_obs(call, ts_ns)
                if built is not None:
                    out.append(built)
    direct = _build_single_tool_obs(obj, ts_ns)
    if direct is not None:
        out.append(direct)
    return out


def _pair_generic_tool_result(obs_list: list[SkillObservation], parsed: Mapping[str, object], text_val: str, ts_ns: int) -> None:
    raw_exit = parsed.get("exit_code")
    exit_m = _EXIT_CODE_RE.search(text_val)
    if not obs_list or not (isinstance(raw_exit, int) or exit_m is not None or bool(text_val)):
        return
    for idx in range(len(obs_list) - 1, -1, -1):
        prev = obs_list[idx]
        if (prev.obs_type in {"tool", "retriever"} or is_plan_subagent_name(prev.name)) and not prev.output_text:
            failed = (
                (isinstance(raw_exit, int) and raw_exit != 0)
                or (exit_m is not None and exit_m.group(1) != "0")
                or bool(parsed.get("isError"))
                or bool(parsed.get("is_error"))
                or _is_mcp_or_runtime_error(text_val)
            )
            cg_provider, cg_matches = _extract_codegraph_metadata(prev.name, text_val)
            paired_attrs = (
                extract_coding_job_attributes(prev.name, prev.input_text, text_val)
                if is_coding_job_span_name(prev.name)
                else extract_plan_span_attributes(prev.name, text_val)
            )
            obs_list[idx] = replace(
                prev,
                status="error" if failed else prev.status,
                output_text=redact_sensitive_text(text_val[:900]),
                end_ns=max(prev.start_ns, ts_ns) if ts_ns > 0 else prev.end_ns,
                cli_outcome=classify_cli_outcome(prev.name, failed=failed) or prev.cli_outcome,
                codegraph_provider=cg_provider or prev.codegraph_provider,
                match_count=cg_matches if cg_matches >= 0 else prev.match_count,
                extra_attrs=paired_attrs or prev.extra_attrs,
            )
            return


def parse_transcript_turns(
    transcript_path: Path,
    *,
    host_slug: str = "unknown",
    skill_map: Mapping[str, str] | None = None,
) -> tuple[ParsedTranscriptTurn, ...]:
    """Parse a host JSONL transcript into one or more debug-rich turns preserving original timestamps."""
    if not transcript_path.is_file():
        return ()
    try:
        raw_lines = transcript_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        fallback_end_ns = int(transcript_path.stat().st_mtime_ns)
        fallback_start_ns = max(1, fallback_end_ns - 1_000_000)
    except OSError:
        return ()

    file_analysis = analyze_turn_transcript(transcript_path, skill_to_plugin=skill_map)
    session_id = transcript_path.parent.parent.parent.name if host_slug == "antigravity" else transcript_path.stem
    buckets: list[dict[str, object]] = []
    cur: dict[str, object] | None = None
    has_structured_turns = False

    def _start_bucket(idx: int, ts_ns: int, explicit_tid: str = "") -> dict[str, object]:
        return {"turn_id": explicit_tid or f"turn-{idx}", "start_ns": ts_ns, "end_ns": ts_ns, "user_input": "", "assistant_output": "", "model": "", "in_tok": 0, "out_tok": 0, "cache_tok": 0, "obs": [], "raw_lines": [], "explicit_err": False, "completed_cleanly": False}

    for ln in raw_lines:
        stripped = ln.strip()
        if not stripped:
            continue
        try:
            parsed: object = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if not isinstance(parsed, dict):
            continue

        for sk in ("session_id", "sessionId", "conversationId"):
            if isinstance(parsed.get(sk), str) and str(parsed[sk]).strip():
                session_id = redact_sensitive_text(str(parsed[sk]).strip())
                break

        ts_ns = _extract_timestamp_ns(parsed)
        rec_type = str(parsed.get("type") or "").upper()
        source = str(parsed.get("source") or "").upper()
        role = str(parsed.get("role") or parsed.get("sender") or parsed.get("author") or "").lower()
        msg_obj = parsed.get("message") if isinstance(parsed.get("message"), dict) else parsed
        assert isinstance(msg_obj, Mapping)
        if not role and isinstance(msg_obj.get("role"), str):
            role = str(msg_obj["role"]).lower()

        is_user_turn = rec_type == "USER_INPUT" or (source == "USER" and rec_type != "GENERIC") or role in {"user", "human"}
        is_assistant = rec_type == "PLANNER_RESPONSE" or source == "MODEL" or role in {"assistant", "model", "agent"}
        text_val = _extract_text_from_content(msg_obj.get("content") or parsed.get("text") or parsed.get("prompt") or parsed.get("note") or "")
        explicit_tid = str(parsed.get("turn_id") or parsed.get("executionNum") or "").strip()

        if is_user_turn:
            cleaned_prompt = _clean_user_prompt(text_val)
            if cleaned_prompt:
                has_structured_turns = True
                if cur is not None and (cur["user_input"] or cur["assistant_output"] or cur["obs"]):
                    buckets.append(cur)
                cur = _start_bucket(len(buckets) + 1, ts_ns, explicit_tid)
                cur["user_input"] = cleaned_prompt
                b_lines = cur["raw_lines"]
                assert isinstance(b_lines, list)
                b_lines.append(stripped)
                continue

        if cur is None:
            cur = _start_bucket(len(buckets) + 1, ts_ns, explicit_tid)
        b_lines = cur["raw_lines"]
        assert isinstance(b_lines, list)
        b_lines.append(stripped)
        if ts_ns > 0:
            if int(str(cur["start_ns"])) == 0 or ts_ns < int(str(cur["start_ns"])):
                cur["start_ns"] = ts_ns
            if ts_ns > int(str(cur["end_ns"])):
                cur["end_ns"] = ts_ns

        obs_list = cur["obs"]
        assert isinstance(obs_list, list)
        if rec_type == "GENERIC" and not is_assistant:
            _pair_generic_tool_result(obs_list, parsed, text_val, ts_ns)
        if is_assistant and text_val:
            has_structured_turns = True
            cur["assistant_output"] = redact_sensitive_text(text_val[:1800])
            if not parsed.get("tool_calls"):
                cur["completed_cleanly"] = True

        m_name, i_tok, o_tok, c_tok = _extract_usage(parsed)
        if not m_name and msg_obj is not parsed:
            m_name, i_tok, o_tok, c_tok = _extract_usage(msg_obj)
        if m_name:
            cur["model"] = m_name
        cur["in_tok"] = int(str(cur["in_tok"])) + i_tok
        cur["out_tok"] = int(str(cur["out_tok"])) + o_tok
        cur["cache_tok"] = int(str(cur["cache_tok"])) + c_tok

        for eo in _extract_tool_or_agent_obs(parsed, ts_ns):
            has_structured_turns = True
            obs_list.append(eo)
            cur["completed_cleanly"] = False
        if parsed.get("passed") is False or (isinstance(parsed.get("returncode"), int) and int(parsed["returncode"]) != 0):
            cur["explicit_err"] = True

    if cur is not None:
        buckets.append(cur)
    if not buckets:
        buckets.append(_start_bucket(1, fallback_start_ns, f"backfill-{transcript_path.stem[:16]}"))

    turns: list[ParsedTranscriptTurn] = []
    unstructured_single_bucket = len(buckets) == 1 and not has_structured_turns
    for idx, b in enumerate(buckets):
        s_ns = int(str(b["start_ns"])) or fallback_start_ns
        e_ns = int(str(b["end_ns"])) or max(s_ns + 1_000_000, fallback_end_ns)
        e_ns = max(e_ns, s_ns + 1_000_000) if e_ns < s_ns else e_ns
        b_obs = list(b["obs"]) if isinstance(b["obs"], list) else []
        b_raw_lines = [str(x) for x in b["raw_lines"]] if isinstance(b["raw_lines"], list) else []
        turn_analysis = file_analysis if unstructured_single_bucket else analyze_transcript_lines(b_raw_lines, skill_to_plugin=skill_map)
        structured_obs_found = len(b_obs) > 0
        if not structured_obs_found and unstructured_single_bucket:
            b_obs.extend(file_analysis.observations)
        last_tool_failed = bool(b_obs and b_obs[-1].status == "error" and not bool(b["completed_cleanly"]))
        has_err = (
            bool(b["explicit_err"])
            or last_tool_failed
            or (not structured_obs_found and unstructured_single_bucket and file_analysis.has_error)
            or (not structured_obs_found and not unstructured_single_bucket and turn_analysis.has_error)
        )
        m_str, in_t, out_t, cache_t, a_out = str(b["model"] or ""), int(str(b["in_tok"])), int(str(b["out_tok"])), int(str(b["cache_tok"])), str(b["assistant_output"] or "")
        if m_str or in_t > 0 or out_t > 0 or a_out:
            b_obs.insert(
                0,
                SkillObservation(name=m_str or "assistant-response", kind="generation", status="error" if has_err else "completed", obs_type="generation", input_text=str(b["user_input"] or ""), output_text=a_out, model_name=m_str, input_tokens=in_t, output_tokens=out_t, start_ns=s_ns, end_ns=e_ns),
            )
        turns.append(
            ParsedTranscriptTurn(
                session_id=session_id,
                turn_id=str(b["turn_id"]),
                host_slug=host_slug,
                start_ns=s_ns,
                end_ns=e_ns,
                user_input=str(b["user_input"] or "") or f"Transcript {transcript_path.name} ({len(raw_lines)} line(s))",
                assistant_output=a_out or ("Turn failed with error" if has_err else f"Completed {len(b_obs)} observation(s)"),
                model_name=m_str,
                input_tokens=in_t,
                output_tokens=out_t,
                plugins=turn_analysis.plugins,
                skills=turn_analysis.skills,
                workflows=turn_analysis.workflows,
                observations=tuple(b_obs),
                has_error=has_err,
                cache_read_tokens=cache_t,
                cited_rule_ids=extract_cited_rule_ids(a_out),
            )
        )
    return tuple(turns)
