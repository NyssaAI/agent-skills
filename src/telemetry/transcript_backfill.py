"""Responsibility: Validate live OTLP and Langfuse MCP connectivity and backfill historical transcripts via per-turn watermarks.
Public interface:
+-- BACKFILL_QUOTA_NOTICE
+-- discover_historical_transcripts()
+-- export_historical_transcripts()
`-- validate_store_connectivity()
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import hashlib
import json
from pathlib import Path
import time

from telemetry.capture_rules import build_skill_to_plugin_map, load_capture_rules, should_export_turn
from telemetry.langfuse_mcp_bridge import load_sealed_langfuse_mcp_connection, probe_langfuse_mcp_initialize
from telemetry.sinks import HttpTransport, _default_transport, resolve_configured_sinks
from telemetry.span_payload import analyze_turn_transcript, redact_sensitive_text
from telemetry.transcript_parser import ParsedTranscriptTurn, parse_transcript_turns
from telemetry.turn_watermark import (
    compute_turn_watermark_key,
    ledger_path,
    load_watermark_ledger,
    resolve_langfuse_traces_url,
    save_watermark_ledger,
)

BACKFILL_QUOTA_NOTICE = "Historical transcript backfill counts as new trace volume in Langfuse; preview with --sample 10 first."


def validate_store_connectivity(
    *,
    user_home: Path,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
    transport: HttpTransport | None = None,
) -> dict[str, object]:
    """Send diagnostic OTLP write pings to enabled stores plus a Langfuse MCP initialize read check."""
    active_transport = transport if transport is not None else _default_transport
    sinks = resolve_configured_sinks(user_home, repo_root=repo_root, env=env)
    if not sinks:
        return {"passed": False, "stores": [], "message": "No enabled telemetry stores configured. Configure Langfuse or PostHog first."}

    ping_record: dict[str, object] = {
        "session_id": "nyssa-connectivity-probe",
        "turn_id": "ping-0",
        "host": "agent-telemetry",
        "skill": "agent-telemetry",
        "workflow": "validate-connectivity",
        "note": "Synthetic store connectivity verification probe",
        "input_text": "agent-telemetry connectivity ping",
        "output_text": "HTTP 2xx probe ok",
        "duration_ms": 1,
        "passed": True,
    }
    results: list[dict[str, object]] = []
    all_ok = True
    has_langfuse = False
    for sink in sinks:
        has_langfuse = has_langfuse or sink.sink_name == "langfuse"
        t0 = time.perf_counter()
        try:
            receipt = sink.export_record(ping_record, active_transport)
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            guidance = ""
            if not receipt.delivered:
                all_ok = False
                guidance = "Verify sealed Public/Secret or Project API key pair via configure-sink." if receipt.status_code in {401, 403} else "Check store endpoint URL and network reachability."
            results.append({"sink": receipt.sink, "endpoint": receipt.endpoint, "delivered": receipt.delivered, "status_code": receipt.status_code, "latency_ms": elapsed_ms, "guidance": guidance})
        except Exception as exc:  # noqa: BLE001
            all_ok = False
            results.append({"sink": sink.sink_name, "endpoint": sink.endpoint, "delivered": False, "status_code": 0, "latency_ms": int((time.perf_counter() - t0) * 1000), "guidance": redact_sensitive_text(f"Connection failed ({type(exc).__name__}).")})

    if has_langfuse:
        if transport is not None:
            mcp_ep, mcp_sk = load_sealed_langfuse_mcp_connection(user_home, repo_root=repo_root, env=env)
            init_bytes = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}).encode("utf-8")
            t0 = time.perf_counter()
            code = transport(mcp_ep, {"Authorization": f"Bearer {mcp_sk}", "Content-Type": "application/json"}, init_bytes) if mcp_sk else 401
            ok = 200 <= code < 300
            all_ok = all_ok and ok
            results.append({"sink": "langfuse-mcp", "endpoint": mcp_ep, "delivered": ok, "status_code": code, "latency_ms": int((time.perf_counter() - t0) * 1000), "guidance": "" if ok else "Verify sealed LANGFUSE_SECRET_KEY."})
        else:
            mcp_res = probe_langfuse_mcp_initialize(user_home=user_home, repo_root=repo_root, env=env)
            all_ok = all_ok and bool(mcp_res.get("delivered"))
            results.append(mcp_res)

    return {"passed": all_ok, "stores": results}


def _looks_like_otlp_export_log(path: Path) -> bool:
    """Return True when an events.jsonl file starts with exported OTLP resourceSpans batches."""
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as handle:
            head = handle.read(4096).lstrip()
    except OSError:
        return False
    return head.startswith('{"resourceSpans"')


def _iter_transcript_sources(user_home: Path, runtime_root: Path | None, extra_roots: Sequence[Path]) -> list[tuple[str, str, Path]]:
    home = user_home.resolve()
    rt = runtime_root.resolve() if runtime_root is not None else (home / ".nyssa-ai" / "agent-skills" / "runtime")
    found: list[tuple[str, str, Path]] = []
    agy_brain = home / ".gemini" / "antigravity-cli" / "brain"
    if agy_brain.is_dir():
        found.extend(("AGY Brain Logs", "antigravity", p) for p in sorted(agy_brain.glob("*/.system_generated/logs/transcript.jsonl")) if p.is_file())
    for label, slug, root_dir in (("Claude Projects", "claude-code", home / ".claude" / "projects"), ("Codex Sessions", "codex", home / ".codex" / "sessions"), ("Hermes Sessions", "hermes", home / ".hermes" / "sessions")):
        if root_dir.is_dir():
            found.extend((label, slug, p) for p in sorted(root_dir.rglob("*.jsonl")) if p.is_file())
    usage_log = rt / "usage" / "events.jsonl"
    if usage_log.is_file() and not _looks_like_otlp_export_log(usage_log):
        found.append(("Runtime Usage Log", "agent-skills", usage_log))
    for extra in extra_roots:
        if extra.is_dir():
            found.extend(("Custom Transcripts", "custom", p) for p in sorted(extra.rglob("*.jsonl")) if p.is_file())
    return found


def discover_historical_transcripts(
    *,
    user_home: Path,
    runtime_root: Path | None = None,
    repo_root: Path | None = None,
    extra_roots: Sequence[Path] = (),
) -> dict[str, object]:
    """Read-only scan of local host transcripts and file/per-turn Trace Export Watermark status."""
    sinks = resolve_configured_sinks(user_home, repo_root=repo_root)
    sink_list = [s.sink_name for s in sinks] or ["default"]
    sink_set = set(sink_list)
    ledger = load_watermark_ledger(ledger_path(user_home, runtime_root))
    rules = load_capture_rules(user_home, repo_root=repo_root)
    skill_map = build_skill_to_plugin_map(user_home, repo_root=repo_root)

    sources_summary: dict[str, dict[str, int]] = {
        "AGY Brain Logs": {"found": 0, "watermarked": 0, "pending": 0, "matching": 0},
        "Claude Projects": {"found": 0, "watermarked": 0, "pending": 0, "matching": 0},
        "Codex Sessions": {"found": 0, "watermarked": 0, "pending": 0, "matching": 0},
        "Runtime Usage Log": {"found": 0, "watermarked": 0, "pending": 0, "matching": 0},
    }
    files_list: list[dict[str, object]] = []

    for label, host_slug, fpath in _iter_transcript_sources(user_home, runtime_root, extra_roots):
        bucket = sources_summary.setdefault(label, {"found": 0, "watermarked": 0, "pending": 0, "matching": 0})
        digest = hashlib.sha256(fpath.read_bytes()).hexdigest()
        is_done = ledger.file_done_for_sinks(digest, sink_set)
        if not is_done:
            turns = parse_transcript_turns(fpath, host_slug=host_slug, skill_map=skill_map)
            is_done = bool(turns) and all(not ledger.pending_sinks_for_turn(compute_turn_watermark_key(host_slug, t.session_id, t.turn_id), digest, sink_list) for t in turns)
        analysis = analyze_turn_transcript(fpath, skill_to_plugin=skill_map)
        matched, _ = should_export_turn(rules=rules, active_plugins=analysis.plugins, active_skills=analysis.skills, has_error=analysis.has_error)
        bucket["found"] += 1
        if is_done:
            bucket["watermarked"] += 1
        else:
            bucket["pending"] += 1
            if matched:
                bucket["matching"] += 1
        files_list.append({"source": label, "host": host_slug, "path": str(fpath), "sha256": digest, "watermarked": is_done, "matches_rules": matched, "plugins": list(analysis.plugins)})

    return {
        "total_found": sum(b["found"] for b in sources_summary.values()),
        "total_watermarked": sum(b["watermarked"] for b in sources_summary.values()),
        "total_pending": sum(b["pending"] for b in sources_summary.values()),
        "matching_pending": sum(b["matching"] for b in sources_summary.values()),
        "rules_filter_active": rules.filters_transcripts,
        "quota_notice": BACKFILL_QUOTA_NOTICE,
        "langfuse_traces_url": resolve_langfuse_traces_url(user_home, repo_root=repo_root),
        "sources": sources_summary,
        "files": files_list,
    }


def _turn_to_export_record(
    turn: ParsedTranscriptTurn,
    capture_detail: str,
    *,
    session_plugins: Sequence[str] = (),
    user_home: Path | None = None,
    repo_root: Path | None = None,
) -> dict[str, object]:
    lead_skill = turn.skills[0] if turn.skills else "foundation"
    lead_wf = turn.workflows[0] if turn.workflows else "historical-session"
    return {
        "session_id": turn.session_id,
        "turn_id": turn.turn_id,
        "host": turn.host_slug,
        "plugin": turn.plugins[0] if turn.plugins else "",
        "plugins": list(turn.plugins),
        "session_plugins": list(session_plugins) if session_plugins else list(turn.plugins),
        "user_home": user_home,
        "repo_root": repo_root,
        "skill": lead_skill,
        "skills": list(turn.skills),
        "workflow": lead_wf,
        "workflows": list(turn.workflows),
        "observations": list(turn.observations),
        "start_ns": turn.start_ns,
        "end_ns": turn.end_ns,
        "trace_name": f"{turn.host_slug}:{lead_skill}:{turn.turn_id}",
        "input_text": turn.user_input,
        "output_text": turn.assistant_output,
        "model_name": turn.model_name,
        "input_tokens": turn.input_tokens,
        "output_tokens": turn.output_tokens,
        "cache_read_tokens": turn.cache_read_tokens,
        "cited_rule_ids": list(turn.cited_rule_ids),
        "capture_detail": capture_detail,
        "note": turn.assistant_output[:240],
        "duration_ms": max(0, int((turn.end_ns - turn.start_ns) // 1_000_000)),
        "passed": not turn.has_error,
    }


def export_historical_transcripts(
    *,
    user_home: Path,
    runtime_root: Path | None = None,
    repo_root: Path | None = None,
    dry_run: bool = False,
    only_matching: bool | None = None,
    sample_limit: int | None = None,
    skip_active_session_id: str | None = None,
    extra_roots: Sequence[Path] = (),
    transport: HttpTransport | None = None,
) -> dict[str, object]:
    """Export pending historical transcript turns read-only and update per-turn Trace Export Watermarks."""
    active_transport = transport if transport is not None else _default_transport
    sinks = resolve_configured_sinks(user_home, repo_root=repo_root)
    sink_names = [s.sink_name for s in sinks]
    sink_by_name = {s.sink_name: s for s in sinks}
    l_path = ledger_path(user_home, runtime_root)
    ledger = load_watermark_ledger(l_path)
    rules = load_capture_rules(user_home, repo_root=repo_root)
    skill_map = build_skill_to_plugin_map(user_home, repo_root=repo_root)
    enforce_filter = rules.filters_transcripts if only_matching is None else only_matching

    exported_files = 0
    exported_turns = 0
    skipped_watermarked = 0
    skipped_unmatched = 0
    failed_deliveries = 0

    for _, host_slug, fpath in _iter_transcript_sources(user_home, runtime_root, extra_roots):
        if sample_limit is not None and sample_limit > 0 and exported_turns >= sample_limit:
            break
        digest = hashlib.sha256(fpath.read_bytes()).hexdigest()
        if sink_names and ledger.file_done_for_sinks(digest, set(sink_names)):
            skipped_watermarked += 1
            continue
        turns = parse_transcript_turns(fpath, host_slug=host_slug, skill_map=skill_map)
        if skip_active_session_id and turns and turns[0].session_id == skip_active_session_id:
            skipped_watermarked += 1
            continue
        pending_pairs = [(t, compute_turn_watermark_key(host_slug, t.session_id, t.turn_id)) for t in turns if ledger.pending_sinks_for_turn(compute_turn_watermark_key(host_slug, t.session_id, t.turn_id), digest, sink_names)]
        if not pending_pairs:
            skipped_watermarked += 1
            continue
        if enforce_filter:
            matched, _ = should_export_turn(rules=rules, active_plugins=turns[-1].plugins if turns else (), active_skills=turns[-1].skills if turns else (), has_error=any(t.has_error for t in turns))
            if not matched:
                skipped_unmatched += 1
                continue
        if dry_run:
            exported_files += 1
            exported_turns += len(pending_pairs) if sample_limit is None else min(len(pending_pairs), max(0, sample_limit - exported_turns))
            continue

        session_plugins = tuple(dict.fromkeys(p for t_item in turns for p in t_item.plugins if p))
        file_delivered_any = False
        all_turns_complete = True
        for turn_obj, t_key in pending_pairs:
            if sample_limit is not None and sample_limit > 0 and exported_turns >= sample_limit:
                all_turns_complete = False
                break
            rec_payload = _turn_to_export_record(
                turn_obj,
                rules.capture_detail,
                session_plugins=session_plugins,
                user_home=user_home,
                repo_root=repo_root,
            )
            delivered_sinks: set[str] = set()
            for s_name in ledger.pending_sinks_for_turn(t_key, digest, sink_names):
                try:
                    receipt = sink_by_name[s_name].export_record(rec_payload, active_transport)
                    if receipt.delivered:
                        delivered_sinks.add(s_name)
                    else:
                        failed_deliveries += 1
                        all_turns_complete = False
                except Exception:  # noqa: BLE001
                    failed_deliveries += 1
                    all_turns_complete = False
            if delivered_sinks:
                ledger.mark_turn_delivered(t_key, delivered_sinks)
                exported_turns += 1
                file_delivered_any = True
        if file_delivered_any:
            exported_files += 1
            if all_turns_complete and sink_names:
                ledger.mark_file_delivered(digest, set(sink_names))

    if not dry_run and exported_turns > 0:
        save_watermark_ledger(l_path, ledger)
    return {
        "passed": failed_deliveries == 0,
        "dry_run": dry_run,
        "sample_limit": sample_limit,
        "exported_files": exported_files,
        "exported_turns": exported_turns,
        "skipped_watermarked": skipped_watermarked,
        "skipped_unmatched": skipped_unmatched,
        "failed_deliveries": failed_deliveries,
        "ledger_path": str(l_path),
        "langfuse_traces_url": resolve_langfuse_traces_url(user_home, repo_root=repo_root),
        "quota_notice": BACKFILL_QUOTA_NOTICE,
    }
