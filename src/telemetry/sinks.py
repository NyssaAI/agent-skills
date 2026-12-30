"""Responsibility: Pluggable multi-store telemetry fan-out across Langfuse (eval OTLP traces), PostHog (/batch/ user paths), and OTLP/HTTP.
Public interface:
+-- SinkDeliveryReceipt
+-- TelemetrySinkLangfuse
+-- TelemetrySinkOtlpHttp
+-- TelemetrySinkPosthog
+-- fan_out_telemetry(record)
`-- resolve_configured_sinks(user_home, repo_root, env)
"""

from __future__ import annotations

import base64
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import urllib.error
import urllib.request
import uuid

from telemetry.otel_config import APPLICATION_NAME, resolve_otel_secret
from telemetry.span_payload import (
    SessionTurnSummary,
    SkillObservation,
    build_otlp_trace_payload,
    redact_sensitive_text,
)

HttpTransport = Callable[[str, dict[str, str], bytes], int]


@dataclass(frozen=True)
class SinkDeliveryReceipt:
    """Isolated delivery outcome for a single telemetry destination store."""

    sink: str
    endpoint: str
    delivered: bool
    status_code: int
    items_sent: int
    error: str | None = None


def _default_transport(url: str, headers: dict[str, str], body: bytes) -> int:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:  # noqa: S310
            return int(resp.status)
    except urllib.error.HTTPError as err:
        return int(err.code)


def _load_layered_telemetry_cfg(user_home: Path, repo_root: Path | None) -> dict[str, object]:
    roots = [user_home.resolve() / ".nyssa-ai"]
    if repo_root is not None and repo_root.resolve() != user_home.resolve():
        roots.append(repo_root.resolve() / ".nyssa-ai")
    merged: dict[str, object] = {}
    for root in roots:
        cfg_path = root / APPLICATION_NAME / "config.json"
        if not cfg_path.is_file():
            continue
        try:
            loaded: object = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(loaded, dict) and isinstance(loaded.get("telemetry"), dict):
            tel = loaded["telemetry"]
            assert isinstance(tel, dict)
            for k, v in tel.items():
                merged[str(k)] = v
    return merged


def _tuple_from_record(record: Mapping[str, object], plural_key: str, single_key: str) -> tuple[str, ...]:
    raw_list = record.get(plural_key)
    if isinstance(raw_list, (list, tuple)):
        vals = [redact_sensitive_text(str(x).strip()) for x in raw_list if str(x).strip()]
        if vals:
            return tuple(vals)
    single = redact_sensitive_text(str(record.get(single_key) or "").strip())
    return (single,) if single else ()


def _record_to_turn_summary(record: Mapping[str, object]) -> SessionTurnSummary:
    session_id = str(record.get("session_id") or record.get("sessionId") or "local-session")
    turn_id = str(record.get("turn_id") or "turn-1")
    host = str(record.get("host") or "unknown")
    plugins = _tuple_from_record(record, "plugins", "plugin")
    skills = _tuple_from_record(record, "skills", "skill")
    workflows = _tuple_from_record(record, "workflows", "workflow")
    repo_name = redact_sensitive_text(str(record.get("repo_name") or "").strip())
    passed = bool(record.get("passed", True))
    note = redact_sensitive_text(str(record.get("note") or ""))
    raw_obs = record.get("observations")
    if isinstance(raw_obs, (list, tuple)) and all(isinstance(o, SkillObservation) for o in raw_obs):
        obs: tuple[SkillObservation, ...] = tuple(raw_obs)
    else:
        lead = workflows[0] if workflows else (skills[0] if skills else "")
        obs = (
            (SkillObservation(name=lead or "turn", kind="workflow", status="completed" if passed else "error", detail=note),)
            if (lead or note)
            else ()
        )
    return SessionTurnSummary(
        session_id=session_id,
        turn_id=turn_id,
        host_name=host,
        foundation_loaded=True,
        active_skills=skills,
        active_workflows=workflows,
        observations=obs,
        active_plugins=plugins,
        repo_name=repo_name,
        has_error=not passed,
        start_ns=int(str(record.get("start_ns") or 0)),
        end_ns=int(str(record.get("end_ns") or 0)),
        trace_name=redact_sensitive_text(str(record.get("trace_name") or "")),
        input_text=redact_sensitive_text(str(record.get("input_text") or "")),
        output_text=redact_sensitive_text(str(record.get("output_text") or note)),
        model_name=redact_sensitive_text(str(record.get("model_name") or "")),
        input_tokens=int(str(record.get("input_tokens") or 0)),
        output_tokens=int(str(record.get("output_tokens") or 0)),
        capture_detail=str(record.get("capture_detail") or "debug"),
        cache_read_tokens=int(str(record.get("cache_read_tokens") or 0)),
        cited_rule_ids=_tuple_from_record(record, "cited_rule_ids", "cited_rule_id"),
        session_plugins=_tuple_from_record(record, "session_plugins", "plugin"),
        user_home=record["user_home"] if isinstance(record.get("user_home"), Path) else None,
        repo_root=record["repo_root"] if isinstance(record.get("repo_root"), Path) else None,
        min_obs_index=max(0, int(str(record.get("min_obs_index") or 0))),
    )


class TelemetrySinkLangfuse:
    """Entity-first OTLP/HTTP trace sink exporting eval-ready session traces to Langfuse."""

    sink_name = "langfuse"

    def __init__(self, endpoint: str, public_key: str, secret_key: str) -> None:
        self.endpoint = endpoint
        token = base64.b64encode(f"{public_key}:{secret_key}".encode("utf-8")).decode("ascii")
        self._headers: dict[str, str] = {
            "Content-Type": "application/json",
            "Authorization": f"Basic {token}",
            "x-langfuse-ingestion-version": "4",
        }

    def export_record(self, record: Mapping[str, object], transport: HttpTransport) -> SinkDeliveryReceipt:
        """Export one turn record as an OTLP JSON span batch to Langfuse."""
        turn = _record_to_turn_summary(record)
        payload = build_otlp_trace_payload(turn)
        body = json.dumps(payload).encode("utf-8")
        code = transport(self.endpoint, dict(self._headers), body)
        ok = 200 <= code < 300
        return SinkDeliveryReceipt(
            sink=self.sink_name,
            endpoint=self.endpoint,
            delivered=ok,
            status_code=code,
            items_sent=1 + len(turn.observations) if ok else 0,
            error=None if ok else f"Langfuse HTTP {code}",
        )


class TelemetrySinkPosthog:
    """Entity-first PostHog /batch/ sink emitting app observability, User Paths, and $ai_span events."""

    sink_name = "posthog"

    def __init__(self, host_url: str, api_key: str, distinct_id: str) -> None:
        clean_host = host_url.rstrip("/")
        self.endpoint = f"{clean_host}/batch/"
        self._api_key = api_key
        self._distinct_id = distinct_id

    def export_record(self, record: Mapping[str, object], transport: HttpTransport) -> SinkDeliveryReceipt:
        """Export feature user-path steps and $ai_span observability events to PostHog /batch/."""
        session_id = str(record.get("session_id") or record.get("sessionId") or "local-session")
        turn_id = str(record.get("turn_id") or "turn-1")
        host = redact_sensitive_text(str(record.get("host") or "unknown"))
        skill = redact_sensitive_text(str(record.get("skill") or "foundation"))
        workflow = redact_sensitive_text(str(record.get("workflow") or "session"))
        note = redact_sensitive_text(str(record.get("note") or ""))
        duration_ms = int(str(record.get("duration_ms") or 0))
        passed = bool(record.get("passed", True))
        ts = str(record.get("timestamp") or datetime.now(timezone.utc).isoformat())

        virtual_url = f"nyssa://{host}/{skill}/{workflow}"
        plugin_val = redact_sensitive_text(str(record.get("plugin") or ""))
        repo_val = redact_sensitive_text(str(record.get("repo_name") or ""))
        common_props: dict[str, object] = {
            "distinct_id": self._distinct_id,
            "$session_id": session_id,
            "$current_url": virtual_url,
            "$pathname": f"/{host}/{skill}/{workflow}",
            "host_platform": host,
            "plugin_name": plugin_val or skill,
            "skill_name": skill,
            "workflow_name": workflow,
            "repo_name": repo_val,
            "turn_id": turn_id,
            "duration_ms": duration_ms,
            "passed": passed,
            "redacted_note": note,
        }
        batch_events: list[dict[str, object]] = [
            {
                "event": "$feature_interaction",
                "uuid": str(uuid.uuid5(uuid.NAMESPACE_URL, f"nyssa:{host}:{session_id}:{turn_id}:$feature_interaction")),
                "properties": {**common_props, "step_kind": "skill_routed"},
                "timestamp": ts,
            },
            {
                "event": "$ai_span",
                "uuid": str(uuid.uuid5(uuid.NAMESPACE_URL, f"nyssa:{host}:{session_id}:{turn_id}:$ai_span")),
                "properties": {
                    **common_props,
                    "$ai_trace_id": hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:32],
                    "$ai_span_name": f"{skill}:{workflow}",
                },
                "timestamp": ts,
            },
        ]
        body = json.dumps({"api_key": self._api_key, "batch": batch_events}).encode("utf-8")
        code = transport(self.endpoint, {"Content-Type": "application/json"}, body)
        ok = 200 <= code < 300
        return SinkDeliveryReceipt(
            sink=self.sink_name,
            endpoint=self.endpoint,
            delivered=ok,
            status_code=code,
            items_sent=len(batch_events) if ok else 0,
            error=None if ok else f"PostHog HTTP {code}",
        )


class TelemetrySinkOtlpHttp:
    """Entity-first generic OTLP/HTTP trace collector sink."""

    sink_name = "otlp"

    def __init__(self, endpoint: str, auth_header: str | None = None) -> None:
        self.endpoint = endpoint
        self._headers: dict[str, str] = {"Content-Type": "application/json"}
        if auth_header:
            self._headers["Authorization"] = auth_header

    def export_record(self, record: Mapping[str, object], transport: HttpTransport) -> SinkDeliveryReceipt:
        """Export one turn record as a standard OTLP/HTTP trace batch."""
        turn = _record_to_turn_summary(record)
        payload = build_otlp_trace_payload(turn)
        body = json.dumps(payload).encode("utf-8")
        code = transport(self.endpoint, dict(self._headers), body)
        ok = 200 <= code < 300
        return SinkDeliveryReceipt(
            sink=self.sink_name,
            endpoint=self.endpoint,
            delivered=ok,
            status_code=code,
            items_sent=1 + len(turn.observations) if ok else 0,
            error=None if ok else f"OTLP HTTP {code}",
        )


def resolve_configured_sinks(
    user_home: Path,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> list[TelemetrySinkLangfuse | TelemetrySinkPosthog | TelemetrySinkOtlpHttp]:
    """Instantiate all enabled and credentialed telemetry sinks across Global and Project config."""
    active_env = env if env is not None else os.environ
    tel_cfg = _load_layered_telemetry_cfg(user_home, repo_root)
    if tel_cfg.get("enabled") is not True and active_env.get("AGENT_SKILLS_TELEMETRY_ENABLED") not in {"1", "true"}:
        return []

    sinks: list[TelemetrySinkLangfuse | TelemetrySinkPosthog | TelemetrySinkOtlpHttp] = []

    # 1. Langfuse Sink
    lf_cfg = tel_cfg.get("langfuse") if isinstance(tel_cfg.get("langfuse"), dict) else {}
    assert isinstance(lf_cfg, dict)
    lf_pk = active_env.get("LANGFUSE_PUBLIC_KEY") or resolve_otel_secret(user_home, "langfuse_public_key", env=active_env)
    lf_sk = active_env.get("LANGFUSE_SECRET_KEY") or resolve_otel_secret(user_home, "langfuse_secret_key", env=active_env)
    lf_base = (
        active_env.get("LANGFUSE_BASE_URL")
        or str(lf_cfg.get("baseUrl") or "")
        or resolve_otel_secret(user_home, "langfuse_base_url", env=active_env)
        or "https://cloud.langfuse.com"
    ).rstrip("/")
    if lf_pk and lf_sk and lf_cfg.get("enabled", True) is not False:
        ep = lf_base if lf_base.endswith("/v1/traces") else f"{lf_base}/api/public/otel/v1/traces"
        sinks.append(TelemetrySinkLangfuse(ep, lf_pk, lf_sk))

    # 2. PostHog Sink
    ph_cfg = tel_cfg.get("posthog") if isinstance(tel_cfg.get("posthog"), dict) else {}
    assert isinstance(ph_cfg, dict)
    ph_key = active_env.get("POSTHOG_API_KEY") or resolve_otel_secret(user_home, "posthog_api_key", env=active_env)
    ph_host = (
        active_env.get("POSTHOG_HOST")
        or str(ph_cfg.get("host") or "")
        or resolve_otel_secret(user_home, "posthog_host", env=active_env)
        or "https://us.i.posthog.com"
    )
    if ph_key and ph_cfg.get("enabled", True) is not False:
        distinct = str(ph_cfg.get("distinctId") or "") or hashlib.sha256(str(user_home.resolve()).encode("utf-8")).hexdigest()[:16]
        sinks.append(TelemetrySinkPosthog(ph_host, ph_key, f"nyssa-{distinct}"))

    # 3. Generic OTLP/HTTP Sink
    otlp_cfg = tel_cfg.get("otlp") if isinstance(tel_cfg.get("otlp"), dict) else {}
    assert isinstance(otlp_cfg, dict)
    otlp_ep = active_env.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT") or str(otlp_cfg.get("endpoint") or "")
    if otlp_ep and otlp_cfg.get("enabled", True) is not False:
        otlp_auth = resolve_otel_secret(user_home, "authorization", env=active_env)
        sinks.append(TelemetrySinkOtlpHttp(otlp_ep, otlp_auth))

    return sinks


def fan_out_telemetry(
    record: Mapping[str, object],
    *,
    user_home: Path,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
    transport: HttpTransport | None = None,
) -> tuple[SinkDeliveryReceipt, ...]:
    """Fan out a telemetry record across all configured stores with strict per-sink error isolation."""
    active_transport = transport if transport is not None else _default_transport
    sinks = resolve_configured_sinks(user_home, repo_root=repo_root, env=env)
    enriched: dict[str, object] = {"user_home": user_home, "repo_root": repo_root, **record}
    receipts: list[SinkDeliveryReceipt] = []
    for sink in sinks:
        try:
            receipts.append(sink.export_record(enriched, active_transport))
        except Exception as exc:  # noqa: BLE001
            receipts.append(
                SinkDeliveryReceipt(
                    sink=sink.sink_name,
                    endpoint=sink.endpoint,
                    delivered=False,
                    status_code=0,
                    items_sent=0,
                    error=redact_sensitive_text(f"{type(exc).__name__}: {exc}"),
                )
            )
    return tuple(receipts)
