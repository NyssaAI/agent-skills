"""Responsibility: Thin compatibility delegate routing 0-inbox captures through file_triage and explicit route maps.
Public interface:
+-- InboxFilingOutcome
+-- InboxFilingReport
`-- file_inbox(vault_root)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from file_operations.executor import execute_file_operations
from manage_vault.vault_schema import (
    VaultLayout,
    detect_vault_preset,
    load_preset_layout,
    resolve_node_path,
    resolve_role_path,
)


@dataclass(frozen=True)
class InboxFilingOutcome:
    """Filing outcome for a single inbox item."""

    source: str
    status: str
    destination: str | None
    reason: str
    candidate_actions: tuple[str, ...] = ()


@dataclass(frozen=True)
class InboxFilingReport:
    """Batch report for deterministic inbox filing."""

    vault_root: str
    dry_run: bool
    filed_count: int
    held_count: int
    items: tuple[InboxFilingOutcome, ...]
    journal_path: str | None = None


def _resolve_explicit_route(vault_root: Path, hint: str, layout: VaultLayout) -> Path | None:
    cleaned = hint.strip().strip("/").replace("\\", "/")
    if not cleaned:
        return None
    inbox_rel = resolve_role_path(layout, "inbox") or ""
    valid_prefixes = tuple(
        p for n in layout.folders
        if n.parent_id is None and n.node_kind == "static"
        for p in (resolve_node_path(layout, n.id),)
        if p and p != inbox_rel
    )
    direct = (vault_root / cleaned).resolve()
    try:
        rel = direct.relative_to(vault_root.resolve()).as_posix()
    except ValueError:
        return None
    if any(rel == pref or rel.startswith(f"{pref}/") for pref in valid_prefixes):
        return direct
    archives_rel = resolve_role_path(layout, "archives") or ""
    search_prefixes = tuple(p for p in valid_prefixes if p != archives_rel)
    matches = [
        (vault_root / pref / cleaned).resolve()
        for pref in search_prefixes
        if (vault_root / pref / cleaned).is_dir()
    ]
    return matches[0] if len(matches) == 1 else None


def file_inbox(
    vault_root: Path,
    *,
    dry_run: bool = False,
    routes: Mapping[str, str] | None = None,
    layout: VaultLayout | None = None,
) -> InboxFilingReport:
    """Route resolved inbox captures into single active vault homes via file_triage scoring."""
    from file_triage.executor import _fold_inbox_fields
    from file_triage.scorer import extract_file_signals, score_candidates

    resolved_root = vault_root.resolve()
    active_layout = layout or load_preset_layout(detect_vault_preset(resolved_root))
    inbox_rel = resolve_role_path(active_layout, "inbox") or "0-inbox"
    inbox_dir = resolved_root / inbox_rel
    if not inbox_dir.is_dir():
        return InboxFilingReport(str(resolved_root), dry_run, 0, 0, (), None)

    active_routes = dict(routes or {})
    outcomes: list[InboxFilingOutcome] = []
    move_pairs: list[tuple[Path, Path]] = []
    pending_rewrites: dict[Path, str] = {}
    planned_outcomes: list[tuple[Path, Path, tuple[str, ...], str]] = []

    for entry in sorted(inbox_dir.iterdir()):
        if entry.name.startswith(".") or not entry.is_file():
            continue
        rel_src = entry.relative_to(resolved_root).as_posix()
        signals = extract_file_signals(entry, resolved_root)
        is_md = entry.suffix.lower() == ".md"
        raw_text = entry.read_text(encoding="utf-8", errors="ignore") if is_md else ""
        rewritten_text = _fold_inbox_fields(raw_text) if is_md else ""

        route_hint = active_routes.get(entry.name) or active_routes.get(rel_src) or signals.filing_hint or ""
        target_loc = _resolve_explicit_route(resolved_root, route_hint, active_layout) if route_hint else None
        if target_loc is None and not route_hint:
            cands = score_candidates(signals, active_layout, resolved_root)
            if cands and cands[0].score >= 70:
                target_loc = (resolved_root / cands[0].relative_dir).resolve()
                route_hint = cands[0].relative_dir

        if target_loc is None:
            outcomes.append(
                InboxFilingOutcome(
                    source=rel_src,
                    status="held",
                    destination=None,
                    reason=f"Ambiguous or missing destination; held in {inbox_rel}/ without archiving.",
                    candidate_actions=signals.candidate_actions,
                )
            )
            continue

        dst_file = (
            target_loc
            if target_loc.suffix.lower() == entry.suffix.lower() and target_loc.suffix
            else target_loc / entry.name
        )
        if is_md and rewritten_text != raw_text:
            pending_rewrites[entry] = rewritten_text
        move_pairs.append((entry, dst_file))
        planned_outcomes.append((entry, dst_file, signals.candidate_actions, route_hint))

    journal_path: str | None = None
    if move_pairs:
        if not dry_run:
            for src_file, new_content in pending_rewrites.items():
                src_file.write_text(new_content, encoding="utf-8")
        batch = execute_file_operations(
            operation="move",
            pairs=move_pairs,
            active_root=resolved_root,
            is_vault_root=True,
            repair_links=True,
            dry_run=dry_run,
        )
        journal_path = batch.journal_path or None
        for src_file, dst_file, actions, route_hint in planned_outcomes:
            rel_src = src_file.relative_to(resolved_root).as_posix()
            rel_dst = dst_file.relative_to(resolved_root).as_posix()
            if batch.passed:
                outcomes.append(
                    InboxFilingOutcome(
                        source=rel_src,
                        status="filed",
                        destination=rel_dst,
                        reason=f"Filed via resolved destination '{route_hint}'.",
                        candidate_actions=actions,
                    )
                )
            else:
                outcomes.append(
                    InboxFilingOutcome(
                        source=rel_src,
                        status="held",
                        destination=None,
                        reason="; ".join(batch.errors) or "Move verification failed.",
                        candidate_actions=actions,
                    )
                )

    outcomes.sort(key=lambda item: item.source)
    filed_cnt = sum(1 for item in outcomes if item.status == "filed")
    held_cnt = sum(1 for item in outcomes if item.status == "held")
    return InboxFilingReport(
        vault_root=str(resolved_root),
        dry_run=dry_run,
        filed_count=filed_cnt,
        held_count=held_cnt,
        items=tuple(outcomes),
        journal_path=journal_path,
    )
