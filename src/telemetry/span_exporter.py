"""Responsibility: Export opt-in session and skill OTLP JSON spans fail-open and emit zero writes when disabled.
Public interface:
+-- SpanExportReceipt
`-- export_session_turn_spans(turn)
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
import json
from pathlib import Path
import urllib.request

from telemetry.otel_config import CollectorConnection
from telemetry.span_payload import SessionTurnSummary, build_otlp_trace_payload


@dataclass(frozen=True)
class SpanExportReceipt:
    """Outcome receipt for an opt-in OTLP turn/session export attempt."""

    exported: bool
    span_count: int
    reason: str
    local_log_written: bool


def _default_otlp_sender(endpoint: str, headers: Mapping[str, str], payload: dict[str, object]) -> None:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=data,
        headers={str(k): str(v) for k, v in headers.items()},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5):
        pass


def export_session_turn_spans(
    turn: SessionTurnSummary,
    *,
    telemetry_enabled: bool,
    connection: CollectorConnection | None = None,
    runtime_root: Path | None = None,
    sender: Callable[[str, Mapping[str, str], dict[str, object]], None] | None = None,
) -> SpanExportReceipt:
    """Export OTLP spans and local usage events strictly when telemetry_enabled is boolean True."""
    if telemetry_enabled is not True:
        return SpanExportReceipt(
            exported=False,
            span_count=0,
            reason="telemetry_disabled",
            local_log_written=False,
        )

    payload = build_otlp_trace_payload(turn)
    span_count = 1 + len(turn.observations)
    local_written = False

    if runtime_root is not None:
        usage_dir = runtime_root.resolve() / "usage"
        usage_dir.mkdir(parents=True, exist_ok=True)
        with (usage_dir / "events.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload) + "\n")
        local_written = True

    if connection is not None and connection.endpoint:
        active_sender = sender if sender is not None else _default_otlp_sender
        try:
            active_sender(connection.endpoint, connection.headers, payload)
        except Exception as exc:
            return SpanExportReceipt(
                exported=False,
                span_count=span_count,
                reason=f"fail_open:{type(exc).__name__}",
                local_log_written=local_written,
            )

    return SpanExportReceipt(
        exported=True,
        span_count=span_count,
        reason="ok",
        local_log_written=local_written,
    )
