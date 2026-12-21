"""Responsibility: Deterministically file 0-inbox captures into resolved PARA destinations via hash-verified moves while holding ambiguous items.
Public interface:
+-- InboxFilingOutcome
+-- InboxFilingReport
`-- file_inbox(vault_root)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
import re

from file_operations.executor import execute_file_operations
from manage_vault.frontmatter_rules import parse_markdown_frontmatter
from manage_vault.vault_schema import (
    VaultLayout,
    detect_vault_preset,
    load_preset_layout,
    resolve_node_path,
    resolve_role_path,
)

_INBOX_INTENT_KEYS = ("filing-hint", "filing-destination", "context")
_ACTION_LINE_RE = re.compile(r"^\s*(?:-\s*\[\s*\]\s+.+|(?:TODO|Action):\s*.+)$", re.I | re.M)
_FM_BLOCK_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.S)


@dataclass(frozen=True)
class InboxFilingOutcome:
    """Filing outcome for a single 0-inbox item."""

    source: str
    status: str
    destination: str | None
    reason: str
    candidate_actions: tuple[str, ...] = ()


@dataclass(frozen=True)
class InboxFilingReport:
    """Batch report for deterministic 0-inbox filing."""

    vault_root: str
    dry_run: bool
    filed_count: int
    held_count: int
    items: tuple[InboxFilingOutcome, ...]
    journal_path: str | None = None


def _extract_candidate_actions(body: str) -> tuple[str, ...]:
    matches = [m.group(0).strip() for m in _ACTION_LINE_RE.finditer(body)]
    return tuple(dict.fromkeys(matches))


def _resolve_target_folder(vault_root: Path, hint: str, layout: VaultLayout) -> Path | None:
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
        if direct.suffix.lower() == ".md":
            return direct
        return direct

    archives_rel = resolve_role_path(layout, "archives") or ""
    search_prefixes = tuple(p for p in valid_prefixes if p != archives_rel)
    candidates: list[Path] = []
    for pref in search_prefixes:
        candidate = vault_root / pref / cleaned
        if candidate.is_dir():
            candidates.append(candidate.resolve())
    if len(candidates) == 1:
        return candidates[0]
    return None


def _fold_inbox_fields_into_markdown(raw_text: str) -> tuple[str, dict[str, str] | None, str]:
    fm, body = parse_markdown_frontmatter(raw_text)
    if fm is None:
        return raw_text, None, body

    notes_to_fold: list[str] = []
    if fm.get("filing-hint"):
        notes_to_fold.append(f"- **Filing hint**: {fm['filing-hint']}")
    if fm.get("context"):
        notes_to_fold.append(f"- **Capture context**: {fm['context']}")

    match = _FM_BLOCK_RE.match(raw_text)
    if not match:
        return raw_text, fm, body

    kept_lines: list[str] = []
    for line in match.group(1).splitlines():
        if ":" in line and line.split(":", 1)[0].strip() in _INBOX_INTENT_KEYS:
            continue
        kept_lines.append(line)

    updated_body = body
    if notes_to_fold:
        context_section = "\n\n## Capture Context\n\n" + "\n".join(notes_to_fold) + "\n"
        updated_body = body.rstrip() + context_section

    rebuilt = "---\n" + "\n".join(kept_lines) + "\n---\n\n" + updated_body.lstrip("\r\n")
    return rebuilt, fm, updated_body


def file_inbox(
    vault_root: Path,
    *,
    dry_run: bool = False,
    routes: Mapping[str, str] | None = None,
    layout: VaultLayout | None = None,
) -> InboxFilingReport:
    """Route resolved inbox captures into single active vault homes without shadow archives."""
    resolved_root = vault_root.resolve()
    active_layout = layout or load_preset_layout(detect_vault_preset(resolved_root))
    inbox_rel = resolve_role_path(active_layout, "inbox") or "inbox"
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
        is_md = entry.suffix.lower() == ".md"
        raw_text = entry.read_text(encoding="utf-8", errors="ignore") if is_md else ""
        rewritten_text, fm, body_text = (
            _fold_inbox_fields_into_markdown(raw_text) if is_md else ("", None, "")
        )
        actions = _extract_candidate_actions(body_text) if is_md else ()

        route_hint = active_routes.get(entry.name) or active_routes.get(rel_src) or ""
        if not route_hint and fm is not None:
            route_hint = fm.get("filing-destination", "") or fm.get("filing-hint", "")

        target_loc = _resolve_target_folder(resolved_root, route_hint, active_layout) if route_hint else None
        if target_loc is None:
            outcomes.append(
                InboxFilingOutcome(
                    source=rel_src,
                    status="held",
                    destination=None,
                    reason=f"Ambiguous or missing destination; held in {inbox_rel}/ without archiving.",
                    candidate_actions=actions,
                )
            )
            continue

        dst_file = target_loc if target_loc.suffix.lower() == entry.suffix.lower() and target_loc.suffix else target_loc / entry.name
        if is_md and rewritten_text != raw_text:
            pending_rewrites[entry] = rewritten_text
        move_pairs.append((entry, dst_file))
        planned_outcomes.append((entry, dst_file, actions, route_hint))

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
