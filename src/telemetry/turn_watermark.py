"""Responsibility: Persist and query schemaVersion 2 file, per-turn, and content-revision Trace Export Watermark ledgers.
Public interface:
+-- WatermarkLedger
+-- compute_turn_revision(end_ns, obs_count, input_tokens, output_tokens, cache_read_tokens)
+-- compute_turn_watermark_key(host_slug, session_id, turn_id)
+-- ledger_path(user_home, runtime_root)
+-- load_watermark_ledger(path)
+-- resolve_langfuse_traces_url(user_home, repo_root)
`-- save_watermark_ledger(path, ledger)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path

from telemetry.otel_config import APPLICATION_NAME


@dataclass
class WatermarkLedger:
    """Backward-compatible v2 Trace Export Watermark storing file SHA-256, per-turn sink sets, and live turn revisions."""

    exported_files: dict[str, list[str]] = field(default_factory=dict)
    exported_turns: dict[str, list[str]] = field(default_factory=dict)
    turn_revisions: dict[str, str] = field(default_factory=dict)
    turn_obs_counts: dict[str, int] = field(default_factory=dict)

    def file_done_for_sinks(self, file_sha256: str, sink_names: set[str]) -> bool:
        """Return True when the exact file SHA-256 has already been delivered to all active sinks."""
        return sink_names.issubset(set(self.exported_files.get(file_sha256, [])))

    def pending_sinks_for_turn(
        self,
        turn_key: str,
        file_sha256: str,
        all_sinks: list[str],
        *,
        revision: str = "",
    ) -> list[str]:
        """Return sinks pending delivery, or all sinks when a live revisioned turn has grown since its last export."""
        prev_rev = self.turn_revisions.get(turn_key, "")
        if revision and prev_rev and prev_rev != revision:
            return list(all_sinks)
        done = set(self.exported_files.get(file_sha256, [])) | set(self.exported_turns.get(turn_key, []))
        return [s for s in all_sinks if s not in done]

    def exported_obs_count(self, turn_key: str) -> int:
        """Return the number of child observations already exported for a live turn watermark key."""
        return max(0, int(self.turn_obs_counts.get(turn_key, 0)))

    def mark_turn_delivered(
        self,
        turn_key: str,
        sinks: set[str],
        *,
        revision: str = "",
        obs_count: int | None = None,
    ) -> None:
        """Record delivered sinks, optional content revision, and exported child observation count for a turn."""
        prev = set(self.exported_turns.get(turn_key, []))
        self.exported_turns[turn_key] = sorted(prev | sinks)
        if revision:
            self.turn_revisions[turn_key] = revision
        if obs_count is not None and obs_count >= 0:
            self.turn_obs_counts[turn_key] = max(self.turn_obs_counts.get(turn_key, 0), int(obs_count))

    def mark_file_delivered(self, file_sha256: str, sinks: set[str]) -> None:
        """Record delivered sinks for an immutable whole-file SHA-256 snapshot."""
        prev = set(self.exported_files.get(file_sha256, []))
        self.exported_files[file_sha256] = sorted(prev | sinks)


def ledger_path(user_home: Path, runtime_root: Path | None) -> Path:
    """Return the canonical exported-ledger.json path inside Global runtime/usage/."""
    rt = runtime_root.resolve() if runtime_root is not None else (user_home.resolve() / ".nyssa-ai" / APPLICATION_NAME / "runtime")
    return rt / "usage" / "exported-ledger.json"


def compute_turn_watermark_key(host_slug: str, session_id: str, turn_id: str) -> str:
    """Compute a deterministic SHA-256 turn-v2 watermark key preserving historical ledger compatibility."""
    raw = f"turn-v2:{host_slug.strip()}:{session_id.strip()}:{turn_id.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def compute_turn_revision(
    end_ns: int,
    obs_count: int,
    input_tokens: int,
    output_tokens: int,
    cache_read_tokens: int = 0,
) -> str:
    """Compute a compact SHA-256 content-growth revision for detecting post-async-wakeup steps inside an active turn."""
    raw = f"rev-v1:{end_ns}:{obs_count}:{input_tokens}:{output_tokens}:{cache_read_tokens}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def load_watermark_ledger(path: Path) -> WatermarkLedger:
    """Load schemaVersion 1 or 2 exported-ledger.json into a WatermarkLedger."""
    if not path.is_file():
        return WatermarkLedger()
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return WatermarkLedger()
    if not isinstance(loaded, dict):
        return WatermarkLedger()

    files_map: dict[str, list[str]] = {}
    raw_files = loaded.get("exported")
    if isinstance(raw_files, Mapping):
        for k, v in raw_files.items():
            if isinstance(v, list):
                files_map[str(k)] = [str(s) for s in v]

    turns_map: dict[str, list[str]] = {}
    raw_turns = loaded.get("exported_turns")
    if isinstance(raw_turns, Mapping):
        for k, v in raw_turns.items():
            if isinstance(v, list):
                turns_map[str(k)] = [str(s) for s in v]

    revs_map: dict[str, str] = {}
    raw_revs = loaded.get("turn_revisions")
    if isinstance(raw_revs, Mapping):
        for k, v in raw_revs.items():
            if isinstance(v, str) and v.strip():
                revs_map[str(k)] = v.strip()

    counts_map: dict[str, int] = {}
    raw_counts = loaded.get("turn_obs_counts")
    if isinstance(raw_counts, Mapping):
        for k, v in raw_counts.items():
            if isinstance(v, int) and v >= 0:
                counts_map[str(k)] = v

    return WatermarkLedger(
        exported_files=files_map,
        exported_turns=turns_map,
        turn_revisions=revs_map,
        turn_obs_counts=counts_map,
    )


def save_watermark_ledger(path: Path, ledger: WatermarkLedger) -> None:
    """Persist schemaVersion 2 exported-ledger.json while retaining v1 'exported' and v2 'exported_turns' keys."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc: dict[str, object] = {
        "schemaVersion": 2,
        "exported": {k: sorted(set(v)) for k, v in sorted(ledger.exported_files.items())},
        "exported_turns": {k: sorted(set(v)) for k, v in sorted(ledger.exported_turns.items())},
    }
    if ledger.turn_revisions:
        doc["turn_revisions"] = dict(sorted(ledger.turn_revisions.items()))
    if ledger.turn_obs_counts:
        doc["turn_obs_counts"] = dict(sorted(ledger.turn_obs_counts.items()))
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


def resolve_langfuse_traces_url(user_home: Path, repo_root: Path | None = None) -> str:
    """Return the configured Langfuse base traces URL for sample-run inspection deep links."""
    roots = [user_home.resolve() / ".nyssa-ai"]
    if repo_root is not None and repo_root.resolve() != user_home.resolve():
        roots.append(repo_root.resolve() / ".nyssa-ai")
    base_url = "https://us.cloud.langfuse.com"
    for root in roots:
        cfg_path = root / APPLICATION_NAME / "config.json"
        if not cfg_path.is_file():
            continue
        try:
            loaded: object = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(loaded, dict) and isinstance(loaded.get("telemetry"), dict):
            lf = loaded["telemetry"].get("langfuse")
            if isinstance(lf, dict) and isinstance(lf.get("baseUrl"), str) and str(lf["baseUrl"]).strip():
                base_url = str(lf["baseUrl"]).strip().rstrip("/")
    return f"{base_url}/traces"
