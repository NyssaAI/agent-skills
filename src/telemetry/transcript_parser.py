"""Responsibility: Parse host JSONL session transcripts into timestamped, secret-redacted debug turns with generation, agent, and tool spans.
Public interface:
+-- ParsedTranscriptTurn
+-- parse_iso_or_epoch_ns(raw_ts)
`-- parse_transcript_turns(transcript_path, host_slug, skill_map)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
import json
from pathlib import Path
import re

from telemetry.model_usage import extract_normalized_usage, extract_tool_window_ns, parse_iso_or_epoch_ns
from telemetry.roi_attributes import extract_cited_rule_ids
from telemetry.span_payload import SkillObservation, analyze_transcript_lines, analyze_turn_transcript, redact_sensitive_text
from telemetry.tool_observation_builder import extract_tool_or_agent_obs, pair_generic_tool_result

_USER_REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.S)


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


def _extract_timestamp_ns(obj: Mapping[str, object]) -> int:
    for tk in ("timestamp", "created_at", "createdAt", "startTime", "time", "ts"):
        ns = parse_iso_or_epoch_ns(obj.get(tk))
        if ns > 0:
            return ns
    return 0


def _close_open_generation(obs_list: list[SkillObservation], open_idx: object, end_ns: int) -> None:
    if isinstance(open_idx, int) and 0 <= open_idx < len(obs_list) and end_ns > 0:
        prev_gen = obs_list[open_idx]
        obs_list[open_idx] = replace(prev_gen, end_ns=max(prev_gen.start_ns, end_ns))


def _finalize_bucket(
    b: Mapping[str, object],
    *,
    session_id: str,
    host_slug: str,
    fallback_start_ns: int,
    fallback_end_ns: int,
    unstructured_single_bucket: bool,
    file_analysis: object,
    skill_map: Mapping[str, str] | None,
) -> ParsedTranscriptTurn:
    s_ns = int(str(b["start_ns"])) or fallback_start_ns
    e_ns = int(str(b["end_ns"])) or max(s_ns + 1_000_000, fallback_end_ns)
    e_ns = max(e_ns, s_ns + 1_000_000) if e_ns < s_ns else e_ns
    b_obs = list(b["obs"]) if isinstance(b["obs"], list) else []
    _close_open_generation(b_obs, b.get("open_gen_idx"), e_ns)
    b_raw_lines = [str(x) for x in b["raw_lines"]] if isinstance(b["raw_lines"], list) else []
    turn_analysis = file_analysis if unstructured_single_bucket else analyze_transcript_lines(b_raw_lines, skill_to_plugin=skill_map)
    non_gen_obs = [o for o in b_obs if o.obs_type != "generation"]
    structured_obs_found = len(non_gen_obs) > 0
    if not structured_obs_found and unstructured_single_bucket:
        b_obs.extend(turn_analysis.observations)  # type: ignore[attr-defined]
    last_tool_failed = bool(non_gen_obs and non_gen_obs[-1].status == "error" and not bool(b["completed_cleanly"]))
    has_err = (
        bool(b["explicit_err"])
        or last_tool_failed
        or (not structured_obs_found and unstructured_single_bucket and bool(turn_analysis.has_error))  # type: ignore[attr-defined]
        or (not structured_obs_found and not unstructured_single_bucket and not bool(b["completed_cleanly"]) and bool(turn_analysis.has_error))  # type: ignore[attr-defined]
    )
    m_str, in_t, out_t, cache_t, a_out = str(b["model"] or ""), int(str(b["in_tok"])), int(str(b["out_tok"])), int(str(b["cache_tok"])), str(b["assistant_output"] or "")
    if has_err:
        for rev_idx in range(len(b_obs) - 1, -1, -1):
            if b_obs[rev_idx].obs_type == "generation":
                b_obs[rev_idx] = replace(b_obs[rev_idx], status="error")
                break
    if not bool(b.get("has_call_gen")) and (m_str or in_t > 0 or out_t > 0 or cache_t > 0 or a_out):
        b_obs.insert(
            0,
            SkillObservation(
                name=m_str or "assistant-response",
                kind="generation",
                status="error" if has_err else "completed",
                obs_type="generation",
                input_text=str(b["user_input"] or ""),
                output_text=a_out,
                model_name=m_str,
                input_tokens=in_t,
                output_tokens=out_t,
                cache_read_tokens=cache_t,
                start_ns=s_ns,
                end_ns=e_ns,
            ),
        )
    return ParsedTranscriptTurn(
        session_id=session_id,
        turn_id=str(b["turn_id"]),
        host_slug=host_slug,
        start_ns=s_ns,
        end_ns=e_ns,
        user_input=str(b["user_input"] or "") or f"Transcript ({len(b_raw_lines)} line(s))",
        assistant_output=a_out or ("Turn failed with error" if has_err else f"Completed {len(b_obs)} observation(s)"),
        model_name=m_str,
        input_tokens=in_t,
        output_tokens=out_t,
        plugins=turn_analysis.plugins,  # type: ignore[attr-defined]
        skills=turn_analysis.skills,  # type: ignore[attr-defined]
        workflows=turn_analysis.workflows,  # type: ignore[attr-defined]
        observations=tuple(b_obs),
        has_error=has_err,
        cache_read_tokens=cache_t,
        cited_rule_ids=extract_cited_rule_ids(a_out),
    )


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
        return {
            "turn_id": explicit_tid or f"turn-{idx}",
            "start_ns": ts_ns,
            "end_ns": ts_ns,
            "user_input": "",
            "assistant_output": "",
            "model": "",
            "in_tok": 0,
            "out_tok": 0,
            "cache_tok": 0,
            "obs": [],
            "raw_lines": [],
            "explicit_err": False,
            "completed_cleanly": False,
            "open_gen_idx": None,
            "has_call_gen": False,
        }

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
        rec_type, source = str(parsed.get("type") or "").upper(), str(parsed.get("source") or "").upper()
        msg_obj = parsed.get("message") if isinstance(parsed.get("message"), dict) else parsed
        assert isinstance(msg_obj, Mapping)
        role = str(parsed.get("role") or parsed.get("sender") or parsed.get("author") or msg_obj.get("role") or "").lower()
        is_user_turn = rec_type == "USER_INPUT" or (source == "USER" and rec_type != "GENERIC") or role in {"user", "human"}
        is_assistant = rec_type == "PLANNER_RESPONSE" or (
            rec_type not in {"GENERIC", "USER_INPUT", "SYSTEM_MESSAGE", "CHECKPOINT"}
            and (source == "MODEL" or role in {"assistant", "model", "agent"})
        )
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
                assert isinstance(cur["raw_lines"], list)
                cur["raw_lines"].append(stripped)
                continue

        if cur is None:
            cur = _start_bucket(len(buckets) + 1, ts_ns, explicit_tid)
        assert isinstance(cur["raw_lines"], list)
        cur["raw_lines"].append(stripped)
        if ts_ns > 0:
            cur["start_ns"] = ts_ns if int(str(cur["start_ns"])) == 0 else min(int(str(cur["start_ns"])), ts_ns)
            cur["end_ns"] = max(int(str(cur["end_ns"])), ts_ns)

        obs_list = cur["obs"]
        assert isinstance(obs_list, list)
        if rec_type == "GENERIC" and not is_assistant:
            t_start, _ = extract_tool_window_ns(text_val, ts_ns, ts_ns)
            _close_open_generation(obs_list, cur.get("open_gen_idx"), t_start or ts_ns)
            cur["open_gen_idx"] = None
            paired_end = pair_generic_tool_result(obs_list, parsed, text_val, ts_ns)
            if paired_end > int(str(cur["end_ns"])):
                cur["end_ns"] = paired_end

        m_name, i_tok, o_tok, c_tok, cw_tok = extract_normalized_usage(parsed)
        if not m_name and i_tok == 0 and o_tok == 0 and c_tok == 0 and msg_obj is not parsed:
            m_name, i_tok, o_tok, c_tok, cw_tok = extract_normalized_usage(msg_obj)
        if m_name:
            cur["model"] = m_name
        cur["in_tok"] = int(str(cur["in_tok"])) + i_tok
        cur["out_tok"] = int(str(cur["out_tok"])) + o_tok
        cur["cache_tok"] = int(str(cur["cache_tok"])) + c_tok

        eff_model = m_name or str(cur["model"] or "")
        red_out = redact_sensitive_text(text_val[:1800]) if (is_assistant and text_val) else ""
        if is_assistant and text_val:
            has_structured_turns = True
            cur["assistant_output"] = red_out
            if not parsed.get("tool_calls"):
                cur["completed_cleanly"] = True
        if (is_assistant or rec_type == "CHECKPOINT") and (m_name or i_tok > 0 or o_tok > 0 or c_tok > 0 or cw_tok > 0 or red_out):
            _close_open_generation(obs_list, cur.get("open_gen_idx"), ts_ns)
            gen_ts = ts_ns or int(str(cur["end_ns"])) or fallback_start_ns
            obs_list.append(
                SkillObservation(
                    name=eff_model or "assistant-response",
                    kind="generation",
                    status="completed",
                    obs_type="generation",
                    input_text=str(cur["user_input"] or ""),
                    output_text=red_out,
                    model_name=eff_model,
                    input_tokens=i_tok,
                    output_tokens=o_tok,
                    cache_read_tokens=c_tok,
                    cache_write_tokens=cw_tok,
                    start_ns=gen_ts,
                    end_ns=gen_ts,
                )
            )
            cur["open_gen_idx"] = len(obs_list) - 1
            cur["has_call_gen"] = True

        for eo in extract_tool_or_agent_obs(parsed, ts_ns):
            has_structured_turns = True
            obs_list.append(eo)
            cur["completed_cleanly"] = False
        if parsed.get("passed") is False or (isinstance(parsed.get("returncode"), int) and int(parsed["returncode"]) != 0):
            cur["explicit_err"] = True

    if cur is not None:
        buckets.append(cur)
    if not buckets:
        buckets.append(_start_bucket(1, fallback_start_ns, f"backfill-{transcript_path.stem[:16]}"))

    unstructured_single_bucket = len(buckets) == 1 and not has_structured_turns
    return tuple(
        _finalize_bucket(
            b,
            session_id=session_id,
            host_slug=host_slug,
            fallback_start_ns=fallback_start_ns,
            fallback_end_ns=fallback_end_ns,
            unstructured_single_bucket=unstructured_single_bucket,
            file_analysis=file_analysis,
            skill_map=skill_map,
        )
        for b in buckets
    )
