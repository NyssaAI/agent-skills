"""Fail-open Stop and SessionEnd OTLP turn/session span exporter hook with situation-based Capture Rules."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from telemetry.capture_rules import (  # noqa: E402
    build_skill_to_plugin_map,
    load_capture_rules,
    should_export_turn,
)
from telemetry.otel_config import resolve_collector_connection  # noqa: E402
from telemetry.sinks import fan_out_telemetry, resolve_configured_sinks  # noqa: E402
from telemetry.span_exporter import export_session_turn_spans  # noqa: E402
from telemetry.span_payload import (  # noqa: E402
    SessionTurnSummary,
    analyze_turn_transcript,
)
from telemetry.transcript_parser import parse_transcript_turns  # noqa: E402
from telemetry.turn_watermark import (  # noqa: E402
    compute_turn_revision,
    compute_turn_watermark_key,
    ledger_path,
    load_watermark_ledger,
    save_watermark_ledger,
)


def _load_session_start_module():
    spec = importlib.util.spec_from_file_location("agent_skills_session_start", ROOT / "hooks" / "session-start.py")
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    try:
        raw = sys.stdin.read().strip()
        payload: dict[str, object] = {}
        if raw:
            loaded: object = json.loads(raw)
            if isinstance(loaded, dict):
                payload = {str(k): v for k, v in loaded.items()}

        user_home = Path.home().resolve()
        cwd_val = payload.get("cwd")
        repo_root = Path(cwd_val).resolve() if isinstance(cwd_val, str) and cwd_val.strip() else Path.cwd().resolve()

        session_mod = _load_session_start_module()
        env_flag = os.environ.get("AGENT_SKILLS_TELEMETRY_ENABLED", "").strip().lower()
        if env_flag in {"1", "true", "yes", "all"}:
            enabled = True
        elif env_flag in {"0", "false", "no"}:
            enabled = False
        elif session_mod is not None:
            enabled = bool(session_mod.is_telemetry_enabled(repo_root=repo_root, user_home=user_home))
        else:
            enabled = False

        if enabled:
            t_path = payload.get("transcript_path") or payload.get("transcriptPath")
            skill_map = build_skill_to_plugin_map(user_home, repo_root=repo_root)
            analysis = (
                analyze_turn_transcript(Path(t_path), skill_to_plugin=skill_map)
                if isinstance(t_path, str) and t_path.strip()
                else analyze_turn_transcript(Path("__missing__"))
            )
            inferred_host = str(
                payload.get("host_name")
                or payload.get("agent_name")
                or ("antigravity" if "conversationId" in payload else "unknown")
            )
            parsed_turns = (
                parse_transcript_turns(Path(t_path), host_slug=inferred_host, skill_map=skill_map)
                if isinstance(t_path, str) and t_path.strip()
                else ()
            )
            latest = parsed_turns[-1] if parsed_turns else None
            turn_plugins = latest.plugins if latest is not None else analysis.plugins
            turn_skills = latest.skills if latest is not None else analysis.skills
            turn_workflows = latest.workflows if latest is not None else analysis.workflows
            turn_err = latest.has_error if latest is not None else analysis.has_error
            rules = load_capture_rules(user_home, repo_root=repo_root)
            allowed, _ = should_export_turn(
                rules=rules,
                active_plugins=turn_plugins or analysis.plugins,
                active_skills=turn_skills or analysis.skills,
                has_error=turn_err,
                cwd=repo_root,
                env_override=env_flag,
            )
            if allowed:
                runtime_root = (
                    session_mod.resolve_runtime_root(cwd=repo_root, repo_root=repo_root, user_home=user_home)
                    if session_mod is not None
                    else (user_home / ".nyssa-ai" / "agent-skills" / "runtime")
                )
                repo_name = repo_root.name if repo_root != user_home else ""
                sess_id = str(payload.get("session_id") or payload.get("conversationId") or (latest.session_id if latest else "local"))
                t_id = str(payload.get("turn_id") or payload.get("executionNum") or (latest.turn_id if latest else "turn-1"))
                obs_tuple = latest.observations if latest is not None else analysis.observations
                sess_plugins = tuple(
                    dict.fromkeys([*(p for pt in parsed_turns for p in pt.plugins), *analysis.plugins, *turn_plugins])
                )
                turn = SessionTurnSummary(
                    session_id=sess_id,
                    turn_id=t_id,
                    host_name=inferred_host,
                    foundation_loaded=True,
                    active_skills=turn_skills,
                    active_workflows=turn_workflows,
                    observations=obs_tuple,
                    active_plugins=turn_plugins,
                    repo_name=repo_name,
                    has_error=turn_err,
                    start_ns=latest.start_ns if latest else 0,
                    end_ns=latest.end_ns if latest else 0,
                    input_text=latest.user_input if latest else "",
                    output_text=latest.assistant_output if latest else "",
                    model_name=latest.model_name if latest else "",
                    input_tokens=latest.input_tokens if latest else 0,
                    output_tokens=latest.output_tokens if latest else 0,
                    capture_detail=rules.capture_detail,
                    cache_read_tokens=latest.cache_read_tokens if latest else 0,
                    cited_rule_ids=latest.cited_rule_ids if latest else (),
                    session_plugins=sess_plugins,
                    user_home=user_home,
                    repo_root=repo_root,
                )
                l_file = ledger_path(user_home, runtime_root)
                w_ledger = load_watermark_ledger(l_file)
                t_key = compute_turn_watermark_key(inferred_host, sess_id, t_id)
                prev_obs_count = w_ledger.exported_obs_count(t_key)
                t_rev = compute_turn_revision(
                    turn.end_ns,
                    len(obs_tuple),
                    turn.input_tokens,
                    turn.output_tokens,
                    turn.cache_read_tokens,
                )
                turn = SessionTurnSummary(
                    session_id=turn.session_id,
                    turn_id=turn.turn_id,
                    host_name=turn.host_name,
                    foundation_loaded=turn.foundation_loaded,
                    active_skills=turn.active_skills,
                    active_workflows=turn.active_workflows,
                    observations=turn.observations,
                    active_plugins=turn.active_plugins,
                    repo_name=turn.repo_name,
                    has_error=turn.has_error,
                    start_ns=turn.start_ns,
                    end_ns=turn.end_ns,
                    input_text=turn.input_text,
                    output_text=turn.output_text,
                    model_name=turn.model_name,
                    input_tokens=turn.input_tokens,
                    output_tokens=turn.output_tokens,
                    capture_detail=turn.capture_detail,
                    cache_read_tokens=turn.cache_read_tokens,
                    cited_rule_ids=turn.cited_rule_ids,
                    session_plugins=turn.session_plugins,
                    user_home=turn.user_home,
                    repo_root=turn.repo_root,
                    min_obs_index=prev_obs_count,
                )
                sinks = resolve_configured_sinks(user_home, repo_root=repo_root)
                if sinks:
                    sink_names = [s.sink_name for s in sinks]
                    pending_sinks = w_ledger.pending_sinks_for_turn(t_key, "", sink_names, revision=t_rev)
                    if pending_sinks:
                        export_session_turn_spans(
                            turn,
                            telemetry_enabled=True,
                            connection=None,
                            runtime_root=runtime_root,
                        )
                        receipts = fan_out_telemetry(
                            {
                                "session_id": turn.session_id,
                                "turn_id": turn.turn_id,
                                "host": turn.host_name,
                                "plugin": turn_plugins[0] if turn_plugins else "",
                                "plugins": list(turn_plugins),
                                "session_plugins": list(sess_plugins),
                                "skill": turn_skills[0] if turn_skills else "foundation",
                                "skills": list(turn_skills),
                                "workflow": turn_workflows[0] if turn_workflows else "turn",
                                "workflows": list(turn_workflows),
                                "observations": list(obs_tuple),
                                "min_obs_index": prev_obs_count,
                                "repo_name": repo_name,
                                "passed": not turn.has_error,
                                "start_ns": turn.start_ns,
                                "end_ns": turn.end_ns,
                                "input_text": turn.input_text,
                                "output_text": turn.output_text,
                                "model_name": turn.model_name,
                                "input_tokens": turn.input_tokens,
                                "output_tokens": turn.output_tokens,
                                "cache_read_tokens": turn.cache_read_tokens,
                                "cited_rule_ids": list(turn.cited_rule_ids),
                                "capture_detail": rules.capture_detail,
                            },
                            user_home=user_home,
                            repo_root=repo_root,
                        )
                        delivered_sinks = {r.sink for r in receipts if r.delivered}
                        if delivered_sinks:
                            w_ledger.mark_turn_delivered(t_key, delivered_sinks, revision=t_rev, obs_count=len(obs_tuple))
                            save_watermark_ledger(l_file, w_ledger)
                elif w_ledger.pending_sinks_for_turn(t_key, "", ["local"], revision=t_rev):
                    conn = resolve_collector_connection(user_home, repo_root=repo_root)
                    export_session_turn_spans(
                        turn,
                        telemetry_enabled=True,
                        connection=conn,
                        runtime_root=runtime_root,
                    )
                    w_ledger.mark_turn_delivered(t_key, {"local"}, revision=t_rev, obs_count=len(obs_tuple))
                    save_watermark_ledger(l_file, w_ledger)
    except Exception:
        pass
    print('{"decision": "allow"}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
