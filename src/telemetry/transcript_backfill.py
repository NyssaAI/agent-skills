"""Responsibility: Validate live multi-store connectivity and backfill historical host transcripts via Trace Export Watermark ledgers.
Public interface:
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
from telemetry.sinks import HttpTransport, _default_transport, resolve_configured_sinks
from telemetry.span_payload import analyze_turn_transcript, redact_sensitive_text


def _ledger_path(user_home: Path, runtime_root: Path | None) -> Path:
    rt = runtime_root.resolve() if runtime_root is not None else (user_home.resolve() / ".nyssa-ai" / "agent-skills" / "runtime")
    return rt / "usage" / "exported-ledger.json"


def _load_ledger(path: Path) -> dict[str, list[str]]:
    if not path.is_file():
        return {}
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(loaded, dict) or not isinstance(loaded.get("exported"), dict):
        return {}
    out: dict[str, list[str]] = {}
    for digest_key, sinks_val in loaded["exported"].items():
        if isinstance(sinks_val, list):
            out[str(digest_key)] = [str(s) for s in sinks_val]
    return out


def _save_ledger(path: Path, ledger: Mapping[str, list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc: dict[str, object] = {
        "schemaVersion": 1,
        "exported": {k: sorted(set(v)) for k, v in sorted(ledger.items())},
    }
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


def validate_store_connectivity(
    *,
    user_home: Path,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
    transport: HttpTransport | None = None,
) -> dict[str, object]:
    """Send a synthetic diagnostic ping to every configured telemetry store and report HTTP status."""
    active_transport = transport if transport is not None else _default_transport
    sinks = resolve_configured_sinks(user_home, repo_root=repo_root, env=env)
    if not sinks:
        return {
            "passed": False,
            "stores": [],
            "message": "No enabled telemetry stores configured. Configure Langfuse or PostHog first.",
        }

    ping_record: dict[str, object] = {
        "session_id": "nyssa-connectivity-probe",
        "turn_id": "ping-0",
        "host": "agent-telemetry",
        "skill": "agent-telemetry",
        "workflow": "validate-connectivity",
        "note": "Synthetic store connectivity verification probe",
        "duration_ms": 1,
        "passed": True,
    }
    results: list[dict[str, object]] = []
    all_ok = True
    for sink in sinks:
        t0 = time.perf_counter()
        try:
            receipt = sink.export_record(ping_record, active_transport)
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            guidance = ""
            if not receipt.delivered:
                all_ok = False
                guidance = (
                    "Verify sealed Public/Secret or Project API key pair via configure-sink."
                    if receipt.status_code in {401, 403}
                    else "Check store endpoint URL and network reachability."
                )
            results.append(
                {
                    "sink": receipt.sink,
                    "endpoint": receipt.endpoint,
                    "delivered": receipt.delivered,
                    "status_code": receipt.status_code,
                    "latency_ms": elapsed_ms,
                    "guidance": guidance,
                }
            )
        except Exception as exc:  # noqa: BLE001
            all_ok = False
            results.append(
                {
                    "sink": sink.sink_name,
                    "endpoint": sink.endpoint,
                    "delivered": False,
                    "status_code": 0,
                    "latency_ms": int((time.perf_counter() - t0) * 1000),
                    "guidance": redact_sensitive_text(f"Connection failed ({type(exc).__name__})."),
                }
            )

    return {"passed": all_ok, "stores": results}


def _iter_transcript_sources(
    user_home: Path,
    runtime_root: Path | None,
    extra_roots: Sequence[Path],
) -> list[tuple[str, str, Path]]:
    home = user_home.resolve()
    rt = runtime_root.resolve() if runtime_root is not None else (home / ".nyssa-ai" / "agent-skills" / "runtime")
    found: list[tuple[str, str, Path]] = []

    agy_brain = home / ".gemini" / "antigravity-cli" / "brain"
    if agy_brain.is_dir():
        for p in sorted(agy_brain.glob("*/.system_generated/logs/transcript.jsonl")):
            if p.is_file():
                found.append(("AGY Brain Logs", "antigravity", p))

    claude_proj = home / ".claude" / "projects"
    if claude_proj.is_dir():
        for p in sorted(claude_proj.rglob("*.jsonl")):
            if p.is_file():
                found.append(("Claude Projects", "claude-code", p))

    codex_sess = home / ".codex" / "sessions"
    if codex_sess.is_dir():
        for p in sorted(codex_sess.rglob("*.jsonl")):
            if p.is_file():
                found.append(("Codex Sessions", "codex", p))

    hermes_sess = home / ".hermes" / "sessions"
    if hermes_sess.is_dir():
        for p in sorted(hermes_sess.rglob("*.jsonl")):
            if p.is_file():
                found.append(("Hermes Sessions", "hermes", p))

    usage_log = rt / "usage" / "events.jsonl"
    if usage_log.is_file():
        found.append(("Runtime Usage Log", "agent-skills", usage_log))

    for extra in extra_roots:
        if extra.is_dir():
            for p in sorted(extra.rglob("*.jsonl")):
                if p.is_file():
                    found.append(("Custom Transcripts", "custom", p))
    return found


def discover_historical_transcripts(
    *,
    user_home: Path,
    runtime_root: Path | None = None,
    repo_root: Path | None = None,
    extra_roots: Sequence[Path] = (),
) -> dict[str, object]:
    """Read-only scan of local host transcripts and Trace Export Watermark status."""
    sinks = resolve_configured_sinks(user_home, repo_root=repo_root)
    sink_names = {s.sink_name for s in sinks} or {"default"}
    ledger = _load_ledger(_ledger_path(user_home, runtime_root))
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
        done_sinks = set(ledger.get(digest, []))
        is_done = sink_names.issubset(done_sinks)
        analysis = analyze_turn_transcript(fpath, skill_to_plugin=skill_map)
        matched, _ = should_export_turn(
            rules=rules,
            active_plugins=analysis.plugins,
            active_skills=analysis.skills,
            has_error=analysis.has_error,
        )
        bucket["found"] += 1
        if is_done:
            bucket["watermarked"] += 1
        else:
            bucket["pending"] += 1
            if matched:
                bucket["matching"] += 1
        files_list.append(
            {
                "source": label,
                "host": host_slug,
                "path": str(fpath),
                "sha256": digest,
                "watermarked": is_done,
                "matches_rules": matched,
                "plugins": list(analysis.plugins),
            }
        )

    total_found = sum(b["found"] for b in sources_summary.values())
    total_done = sum(b["watermarked"] for b in sources_summary.values())
    total_pending = sum(b["pending"] for b in sources_summary.values())
    total_matching = sum(b["matching"] for b in sources_summary.values())
    return {
        "total_found": total_found,
        "total_watermarked": total_done,
        "total_pending": total_pending,
        "matching_pending": total_matching,
        "rules_filter_active": rules.filters_transcripts,
        "sources": sources_summary,
        "files": files_list,
    }


def _summarize_transcript_readonly(
    fpath: Path,
    host_slug: str,
    skill_map: Mapping[str, str],
) -> tuple[dict[str, object], tuple[str, ...], tuple[str, ...], bool]:
    raw_lines = fpath.read_text(encoding="utf-8", errors="ignore").splitlines()
    analysis = analyze_turn_transcript(fpath, skill_to_plugin=skill_map)
    session_id = fpath.parent.parent.parent.name if host_slug == "antigravity" else fpath.stem
    skill = analysis.skills[0] if analysis.skills else "foundation"
    workflow = analysis.workflows[0] if analysis.workflows else "historical-session"
    for ln in raw_lines[:200]:
        if not ln.strip():
            continue
        try:
            obj: object = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            if isinstance(obj.get("session_id"), str):
                session_id = str(obj["session_id"])
            elif isinstance(obj.get("sessionId"), str):
                session_id = str(obj["sessionId"])
            if skill == "foundation" and isinstance(obj.get("skill"), str):
                skill = str(obj["skill"])
            elif skill == "foundation" and isinstance(obj.get("tool"), str):
                skill = str(obj["tool"])
            if workflow == "historical-session" and isinstance(obj.get("workflow"), str):
                workflow = str(obj["workflow"])
    plugins = analysis.plugins or ((skill_map[skill],) if skill in skill_map else ())
    skills = analysis.skills or ((skill,) if skill != "foundation" else ())
    rec: dict[str, object] = {
        "session_id": redact_sensitive_text(session_id),
        "turn_id": f"backfill-{fpath.stem[:16]}",
        "host": host_slug,
        "plugin": plugins[0] if plugins else "",
        "plugins": list(plugins),
        "skill": redact_sensitive_text(skill),
        "skills": list(skills),
        "workflow": redact_sensitive_text(workflow),
        "workflows": list(analysis.workflows),
        "observations": list(analysis.observations),
        "note": f"Backfilled {len(raw_lines)} event line(s) with strict redaction",
        "duration_ms": 0,
        "passed": not analysis.has_error,
    }
    return rec, plugins, skills, analysis.has_error


def export_historical_transcripts(
    *,
    user_home: Path,
    runtime_root: Path | None = None,
    repo_root: Path | None = None,
    dry_run: bool = False,
    only_matching: bool | None = None,
    extra_roots: Sequence[Path] = (),
    transport: HttpTransport | None = None,
) -> dict[str, object]:
    """Export pending historical transcripts read-only and update Trace Export Watermark ledger."""
    active_transport = transport if transport is not None else _default_transport
    sinks = resolve_configured_sinks(user_home, repo_root=repo_root)
    l_path = _ledger_path(user_home, runtime_root)
    ledger = _load_ledger(l_path)
    rules = load_capture_rules(user_home, repo_root=repo_root)
    skill_map = build_skill_to_plugin_map(user_home, repo_root=repo_root)
    enforce_filter = rules.filters_transcripts if only_matching is None else only_matching

    exported_files = 0
    skipped_watermarked = 0
    skipped_unmatched = 0
    failed_deliveries = 0

    for _, host_slug, fpath in _iter_transcript_sources(user_home, runtime_root, extra_roots):
        digest = hashlib.sha256(fpath.read_bytes()).hexdigest()
        done_for_digest = set(ledger.get(digest, []))
        pending_sinks = [s for s in sinks if s.sink_name not in done_for_digest]
        if not pending_sinks:
            skipped_watermarked += 1
            continue
        record, plugins, skills, has_err = _summarize_transcript_readonly(fpath, host_slug, skill_map)
        if enforce_filter:
            matched, _ = should_export_turn(rules=rules, active_plugins=plugins, active_skills=skills, has_error=has_err)
            if not matched:
                skipped_unmatched += 1
                continue
        if dry_run:
            exported_files += 1
            continue

        delivered_any = False
        for sink in pending_sinks:
            try:
                rec = sink.export_record(record, active_transport)
                if rec.delivered:
                    done_for_digest.add(sink.sink_name)
                    delivered_any = True
                else:
                    failed_deliveries += 1
            except Exception:  # noqa: BLE001
                failed_deliveries += 1

        if delivered_any:
            ledger[digest] = sorted(done_for_digest)
            exported_files += 1

    if not dry_run and exported_files > 0:
        _save_ledger(l_path, ledger)

    return {
        "passed": failed_deliveries == 0,
        "dry_run": dry_run,
        "exported_files": exported_files,
        "skipped_watermarked": skipped_watermarked,
        "skipped_unmatched": skipped_unmatched,
        "failed_deliveries": failed_deliveries,
        "ledger_path": str(l_path),
    }
