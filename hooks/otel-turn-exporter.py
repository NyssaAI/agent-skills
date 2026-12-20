"""Fail-open Stop and SessionEnd OTLP turn/session span exporter hook."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from telemetry.otel_config import resolve_collector_connection  # noqa: E402
from telemetry.sinks import fan_out_telemetry  # noqa: E402
from telemetry.span_exporter import export_session_turn_spans  # noqa: E402
from telemetry.span_payload import (  # noqa: E402
    SessionTurnSummary,
    parse_turn_transcript,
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
        if env_flag in {"1", "true", "yes"}:
            enabled = True
        elif env_flag in {"0", "false", "no"}:
            enabled = False
        elif session_mod is not None:
            enabled = bool(session_mod.is_telemetry_enabled(repo_root=repo_root, user_home=user_home))
        else:
            enabled = False

        if enabled:
            runtime_root = (
                session_mod.resolve_runtime_root(cwd=repo_root, repo_root=repo_root, user_home=user_home)
                if session_mod is not None
                else (user_home / ".nyssa-ai" / "agent-skills" / "runtime")
            )
            t_path = payload.get("transcript_path") or payload.get("transcriptPath")
            skills, workflows, obs = (
                parse_turn_transcript(Path(t_path))
                if isinstance(t_path, str) and t_path.strip()
                else ((), (), ())
            )
            inferred_host = str(
                payload.get("host_name")
                or payload.get("agent_name")
                or ("antigravity" if "conversationId" in payload else "unknown")
            )
            turn = SessionTurnSummary(
                session_id=str(payload.get("session_id") or payload.get("conversationId") or "local"),
                turn_id=str(payload.get("turn_id") or payload.get("executionNum") or "turn-1"),
                host_name=inferred_host,
                foundation_loaded=True,
                active_skills=skills,
                active_workflows=workflows,
                observations=obs,
            )
            conn = resolve_collector_connection(user_home, repo_root=repo_root)
            export_session_turn_spans(
                turn,
                telemetry_enabled=True,
                connection=conn,
                runtime_root=runtime_root,
            )
            fan_out_telemetry(
                {
                    "session_id": turn.session_id,
                    "turn_id": turn.turn_id,
                    "host": turn.host_name,
                    "skill": turn.active_skills[0] if turn.active_skills else "foundation",
                    "workflow": turn.active_workflows[0] if turn.active_workflows else "turn",
                    "passed": True,
                },
                user_home=user_home,
                repo_root=repo_root,
            )
    except Exception:
        pass
    print('{"decision": "allow"}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
