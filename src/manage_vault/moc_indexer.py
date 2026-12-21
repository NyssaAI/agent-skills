"""Responsibility: Automatically generate, refresh, split (L0 to L1 at 15+ notes), and non-destructively prune Area and Resource MOCs.
Public interface:
+-- MocSyncReport
`-- sync_mocs(vault_root)
"""

from __future__ import annotations

from dataclasses import dataclass
import datetime as dt
import os
from pathlib import Path
import re

from manage_vault.archive_manager import archive_item
from manage_vault.frontmatter_rules import parse_markdown_frontmatter
from manage_vault.vault_schema import (
    VaultLayout,
    detect_vault_preset,
    effective_moc_enabled,
    load_preset_layout,
    resolve_node_path,
    resolve_role_path,
)

_MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)\s#]+)(?:#[^)\s]*)?\)")
_L0_RE = re.compile(r"^00-[a-z0-9-]+-index\.md$")
_L1_RE = re.compile(r"^01-([a-z0-9-]+)-index\.md$")
_SPARSE_L1_THRESHOLD = 2


@dataclass(frozen=True)
class MocSyncReport:
    """Summary of automatic L0/L1 Map of Content indexing and dead-link pruning."""

    vault_root: str
    created_mocs: tuple[str, ...]
    updated_mocs: tuple[str, ...]
    split_l1_mocs: tuple[str, ...]
    pruned_links: int
    archived_sparse_l1: tuple[str, ...]
    skipped_canonical: tuple[str, ...]


def _title_from_slug(slug: str) -> str:
    return " ".join(part.capitalize() for part in slug.split("-") if part)


def _count_dead_links(moc_file: Path, archives_name: str = "4-archives") -> int:
    if not moc_file.is_file():
        return 0
    dead = 0
    text = moc_file.read_text(encoding="utf-8", errors="ignore")
    for match in _MD_LINK_RE.finditer(text):
        target = match.group(1)
        if "://" in target or target.startswith(("mailto:", "/")):
            continue
        resolved = (moc_file.parent / target).resolve()
        if not resolved.exists() or archives_name in resolved.parts:
            dead += 1
    return dead


def _active_projects_by_area(vault_root: Path, projects_rel: str = "1-projects") -> dict[str, list[tuple[str, Path]]]:
    mapping: dict[str, list[tuple[str, Path]]] = {}
    projects_dir = vault_root / projects_rel
    if not projects_dir.is_dir():
        return mapping
    for proj_dir in sorted(projects_dir.iterdir()):
        if not proj_dir.is_dir() or proj_dir.name.startswith("."):
            continue
        idx_file = proj_dir / "project-index.md"
        if not idx_file.is_file():
            continue
        fm, _ = parse_markdown_frontmatter(idx_file.read_text(encoding="utf-8", errors="ignore"))
        if fm is None:
            continue
        state = fm.get("state", "").strip().lower()
        if state in {"completed", "cancelled"}:
            continue
        area_slug = fm.get("area", "").strip().lower()
        if area_slug:
            mapping.setdefault(area_slug, []).append((_title_from_slug(proj_dir.name), idx_file))
    return mapping


def _discover_domain_notes(domain_dir: Path) -> tuple[dict[str, list[Path]], list[Path]]:
    by_subtopic: dict[str, list[Path]] = {}
    general_notes: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(domain_dir):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d != "attachments")
        current = Path(dirpath)
        rel_dir = current.relative_to(domain_dir)
        for fname in sorted(filenames):
            if fname.startswith(".") or not fname.lower().endswith(".md"):
                continue
            if _L0_RE.match(fname) or _L1_RE.match(fname) or fname == "glossary.md":
                continue
            note_path = current / fname
            fm, _ = parse_markdown_frontmatter(note_path.read_text(encoding="utf-8", errors="ignore"))
            subtopic = ""
            if fm is not None:
                subtopic = fm.get("subtopic", "").strip().lower()
            if not subtopic and len(rel_dir.parts) >= 1 and not rel_dir.parts[0].isdigit():
                subtopic = rel_dir.parts[0].lower()
            if subtopic and re.fullmatch(r"[a-z0-9-]+", subtopic):
                by_subtopic.setdefault(subtopic, []).append(note_path)
            else:
                general_notes.append(note_path)
    return by_subtopic, general_notes


def _render_moc_markdown(
    *,
    title: str,
    created: str,
    overview: str,
    l1_links: list[tuple[str, str]],
    project_links: list[tuple[str, str]],
    note_links: list[tuple[str, str]],
) -> str:
    lines = [
        "---",
        "type: moc",
        f"created: {created}",
        "document-maturity: draft",
        "tags: [moc]",
        "---",
        "",
        f"# {title}",
        "",
        overview,
    ]
    if project_links:
        lines.extend(["", "## Active Projects", ""])
        for label, rel in project_links:
            lines.append(f"- [{label}]({rel})")
    if l1_links:
        lines.extend(["", "## Subtopic Maps", ""])
        for label, rel in l1_links:
            lines.append(f"- [{label}]({rel})")
    if note_links:
        lines.extend(["", "## Key Notes", ""])
        for label, rel in note_links:
            lines.append(f"- [{label}]({rel})")
    lines.append("")
    return "\n".join(lines)


def sync_mocs(
    vault_root: Path,
    *,
    today: str | None = None,
    split_threshold: int = 15,
    allow_canonical_overwrite: bool = False,
    layout: VaultLayout | None = None,
) -> MocSyncReport:
    """Create, update, split (L0 -> L1 at split_threshold), and prune MOCs across the active VaultLayout."""
    resolved_root = vault_root.resolve()
    active_layout = layout or load_preset_layout(detect_vault_preset(resolved_root))
    projects_rel = (resolve_role_path(active_layout, "projects") or "1-projects").strip("/")
    archives_rel = (resolve_role_path(active_layout, "archives") or "4-archives").strip("/")
    archives_name = Path(archives_rel).parts[0]
    stamp_date = today or dt.date.today().isoformat()
    projects_by_area = _active_projects_by_area(resolved_root, projects_rel=projects_rel)

    created: list[str] = []
    updated: list[str] = []
    split_l1: list[str] = []
    archived_l1: list[str] = []
    skipped_canonical: list[str] = []
    pruned_total = 0

    domain_roots: list[tuple[str, Path, bool]] = []
    seen_dirs: set[Path] = set()
    if active_layout.preset == "para":
        for para_cat in ("2-areas", "3-resources"):
            cat_dir = resolved_root / para_cat
            if not cat_dir.is_dir():
                continue
            for child in sorted(cat_dir.iterdir()):
                if not child.is_dir() or child.name.startswith("."):
                    continue
                if para_cat == "2-areas" and child.name == "daily-plans":
                    continue
                if para_cat == "3-resources" and child.name == "glossary":
                    continue
                seen_dirs.add(child.resolve())
                domain_roots.append((para_cat, child, child.name != "people"))
    else:
        for node in active_layout.folders:
            if node.node_kind != "static" or not effective_moc_enabled(node):
                continue
            rel_p = resolve_node_path(active_layout, node.id)
            if not rel_p:
                continue
            cand = resolved_root / rel_p
            if cand.is_dir() and cand.resolve() not in seen_dirs:
                seen_dirs.add(cand.resolve())
                parent_lbl = Path(rel_p).parent.as_posix() if "/" in rel_p else rel_p
                domain_roots.append((parent_lbl, cand, node.allow_l1_split))

    for para_cat, domain_dir, allow_l1 in domain_roots:
        slug = domain_dir.name
        l0_path = domain_dir / f"00-{slug}-index.md"
        rel_l0 = l0_path.relative_to(resolved_root).as_posix()

        if l0_path.is_file():
            fm_existing, _ = parse_markdown_frontmatter(l0_path.read_text(encoding="utf-8", errors="ignore"))
            if fm_existing and fm_existing.get("canonical", "").strip().lower() == "true" and not allow_canonical_overwrite:
                skipped_canonical.append(rel_l0)
                continue
            pruned_total += _count_dead_links(l0_path, archives_name=archives_name)

        by_subtopic, general_notes = _discover_domain_notes(domain_dir)

        for existing_l1 in sorted(domain_dir.glob("01-*-index.md")):
            m_l1 = _L1_RE.match(existing_l1.name)
            if not m_l1:
                continue
            sub_slug = m_l1.group(1)
            sub_notes = by_subtopic.get(sub_slug, [])
            pruned_total += _count_dead_links(existing_l1, archives_name=archives_name)
            if len(sub_notes) <= _SPARSE_L1_THRESHOLD:
                rel_sparse = existing_l1.relative_to(resolved_root).as_posix()
                arch_res = archive_item(
                    resolved_root,
                    rel_sparse,
                    reason="Retired sparse L1 subtopic MOC back into L0 index",
                    archived_date=stamp_date,
                    allow_area_archive=True,
                    layout=active_layout,
                )
                if arch_res.passed:
                    archived_l1.append(rel_sparse)

        l1_links: list[tuple[str, str]] = []
        l0_notes: list[Path] = list(general_notes)

        for sub_slug, sub_notes in sorted(by_subtopic.items()):
            l1_file = domain_dir / f"01-{sub_slug}-index.md"
            if allow_l1 and (len(sub_notes) >= split_threshold or l1_file.is_file()):
                was_new_l1 = not l1_file.is_file()
                sub_note_links = [
                    (_title_from_slug(n.stem), Path(os.path.relpath(n, domain_dir)).as_posix())
                    for n in sub_notes
                ]
                l1_content = _render_moc_markdown(
                    title=f"{_title_from_slug(slug)}: {_title_from_slug(sub_slug)}",
                    created=stamp_date,
                    overview=f"Focused L1 subtopic Map of Content for `{sub_slug}` notes within `{slug}`.",
                    l1_links=[],
                    project_links=[],
                    note_links=sub_note_links,
                )
                l1_file.write_text(l1_content, encoding="utf-8")
                rel_l1 = l1_file.relative_to(resolved_root).as_posix()
                if was_new_l1:
                    created.append(rel_l1)
                    split_l1.append(rel_l1)
                else:
                    updated.append(rel_l1)
                l1_links.append((f"{_title_from_slug(sub_slug)} Map ({len(sub_notes)} notes)", l1_file.name))
            else:
                l0_notes.extend(sub_notes)

        l0_notes.sort()
        proj_entries = (
            [
                (label, Path(os.path.relpath(p_idx, domain_dir)).as_posix())
                for label, p_idx in projects_by_area.get(slug, [])
            ]
            if para_cat == "2-areas"
            else []
        )
        note_entries = [
            (_title_from_slug(n.stem), Path(os.path.relpath(n, domain_dir)).as_posix())
            for n in l0_notes
        ]

        if not l0_path.is_file() and not l1_links and not proj_entries and not note_entries:
            continue

        was_new_l0 = not l0_path.is_file()
        existing_created = stamp_date
        if not was_new_l0:
            old_fm, _ = parse_markdown_frontmatter(l0_path.read_text(encoding="utf-8", errors="ignore"))
            if old_fm and old_fm.get("created"):
                existing_created = old_fm["created"]

        l0_content = _render_moc_markdown(
            title=f"{_title_from_slug(slug)} Index",
            created=existing_created,
            overview=f"Primary L0 Map of Content for `{para_cat}/{slug}/`.",
            l1_links=l1_links,
            project_links=proj_entries,
            note_links=note_entries,
        )
        if was_new_l0:
            l0_path.write_text(l0_content, encoding="utf-8")
            created.append(rel_l0)
        else:
            prev_text = l0_path.read_text(encoding="utf-8", errors="ignore")
            if prev_text != l0_content:
                l0_path.write_text(l0_content, encoding="utf-8")
                updated.append(rel_l0)

    return MocSyncReport(
        vault_root=str(resolved_root),
        created_mocs=tuple(created),
        updated_mocs=tuple(updated),
        split_l1_mocs=tuple(split_l1),
        pruned_links=pruned_total,
        archived_sparse_l1=tuple(archived_l1),
        skipped_canonical=tuple(skipped_canonical),
    )
