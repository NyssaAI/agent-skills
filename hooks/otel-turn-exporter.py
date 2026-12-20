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
            rules = load_capture_rules(user_home, repo_root=repo_root)
            allowed, _ = should_export_turn(
                rules=rules,
                active_plugins=analysis.plugins,
                active_skills=analysis.skills,
                has_error=analysis.has_error,
                cwd=repo_root,
                env_override=env_flag,
            )
            if allowed:
                runtime_root = (
                    session_mod.resolve_runtime_root(cwd=repo_root, repo_root=repo_root, user_home=user_home)
                    if session_mod is not None
                    else (user_home / ".nyssa-ai" / "agent-skills" / "runtime")
                )
                inferred_host = str(
                    payload.get("host_name")
                    or payload.get("agent_name")
                    or ("antigravity" if "conversationId" in payload else "unknown")
                )
                repo_name = repo_root.name if repo_root != user_home else ""
                turn = SessionTurnSummary(
                    session_id=str(payload.get("session_id") or payload.get("conversationId") or "local"),
                    turn_id=str(payload.get("turn_id") or payload.get("executionNum") or "turn-1"),
                    host_name=inferred_host,
                    foundation_loaded=True,
                    active_skills=analysis.skills,
                    active_workflows=analysis.workflows,
                    observations=analysis.observations,
                    active_plugins=analysis.plugins,
                    repo_name=repo_name,
                    has_error=analysis.has_error,
                )
                sinks = resolve_configured_sinks(user_home, repo_root=repo_root)
                if sinks:
                    export_session_turn_spans(
                        turn,
                        telemetry_enabled=True,
                        connection=None,
                        runtime_root=runtime_root,
                    )
                    fan_out_telemetry(
                        {
                            "session_id": turn.session_id,
                            "turn_id": turn.turn_id,
                            "host": turn.host_name,
                            "plugin": analysis.plugins[0] if analysis.plugins else "",
                            "plugins": list(analysis.plugins),
                            "skill": analysis.skills[0] if analysis.skills else "foundation",
                            "skills": list(analysis.skills),
                            "workflow": analysis.workflows[0] if analysis.workflows else "turn",
                            "workflows": list(analysis.workflows),
                            "observations": list(analysis.observations),
                            "repo_name": repo_name,
                            "passed": not analysis.has_error,
                        },
                        user_home=user_home,
                        repo_root=repo_root,
                    )
                else:
                    conn = resolve_collector_connection(user_home, repo_root=repo_root)
                    export_session_turn_spans(
                        turn,
                        telemetry_enabled=True,
                        connection=conn,
                        runtime_root=runtime_root,
                    )
    except Exception:
        pass
    print('{"decision": "allow"}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
