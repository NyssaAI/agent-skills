"""Responsibility: Enforce canonical 4-archives/ placement and dated reactivation for PARA projects, notes, and Source Records.
Public interface:
+-- ArchiveResult
+-- archive_item(vault_root, target_rel)
`-- reactivate_item(vault_root, archived_rel, destination_rel)
"""

from __future__ import annotations

from dataclasses import dataclass
import datetime as dt
import hashlib
import os
from pathlib import Path
import re

from file_operations.executor import execute_file_operations
from manage_vault.frontmatter_rules import parse_markdown_frontmatter
from manage_vault.vault_schema import (
    VaultLayout,
    detect_vault_preset,
    load_preset_layout,
    resolve_role_path,
)

_FM_BLOCK_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.S)
_MOC_FILENAME_RE = re.compile(r"^0[01]-[a-z0-9-]+-index\.md$")


@dataclass(frozen=True)
class ArchiveResult:
    """Outcome summary for an archive or reactivation lifecycle operation."""

    vault_root: str
    action: str
    source: str
    destination: str
    companion_metadata_path: str | None
    passed: bool
    error: str | None = None


def _stamp_archive_frontmatter(raw_text: str, *, archived: str, archived_from: str, reason: str) -> str:
    match = _FM_BLOCK_RE.match(raw_text)
    archive_lines = [
        f"archived: {archived}",
        f"archived-from: {archived_from}",
        f"archive-reason: {reason}",
    ]
    if not match:
        header = "---\n" + "\n".join(archive_lines) + "\n---\n\n"
        return header + raw_text.lstrip("\r\n")

    cleaned_lines = [
        line for line in match.group(1).splitlines()
        if ":" not in line or line.split(":", 1)[0].strip() not in {"archived", "archived-from", "archive-reason"}
    ]
    cleaned_lines.extend(archive_lines)
    return "---\n" + "\n".join(cleaned_lines) + "\n---\n" + raw_text[match.end() :]


def _clear_archive_frontmatter_to_history(raw_text: str, *, reactivated_date: str) -> str:
    fm, body = parse_markdown_frontmatter(raw_text)
    match = _FM_BLOCK_RE.match(raw_text)
    if fm is None or not match:
        return raw_text

    prev_date = fm.get("archived", "unknown")
    prev_from = fm.get("archived-from", "unknown")
    prev_reason = fm.get("archive-reason", "unspecified")
    kept_lines = [
        line for line in match.group(1).splitlines()
        if ":" not in line or line.split(":", 1)[0].strip() not in {"archived", "archived-from", "archive-reason"}
    ]
    history_bullet = (
        f"- **{reactivated_date}**: Reactivated (previously archived `{prev_date}` "
        f"from `{prev_from}`; reason: {prev_reason}).\n"
    )
    if "## Reactivation History" in body:
        updated_body = body.rstrip() + "\n" + history_bullet
    else:
        updated_body = body.rstrip() + "\n\n## Reactivation History\n\n" + history_bullet
    return "---\n" + "\n".join(kept_lines) + "\n---\n\n" + updated_body.lstrip("\r\n")


def _cleanup_empty_dirs(start_dir: Path, stop_root: Path) -> None:
    current = start_dir.resolve()
    stop = stop_root.resolve()
    while current != stop and stop in current.parents:
        if current.is_dir() and not any(current.iterdir()):
            current.rmdir()
            current = current.parent
        else:
            break


def archive_item(
    vault_root: Path,
    target_rel: str,
    *,
    reason: str,
    archived_date: str | None = None,
    allow_area_archive: bool = False,
    layout: VaultLayout | None = None,
) -> ArchiveResult:
    """Archive an active Project folder, Markdown note, or native Source Record into roles.archives."""
    resolved_root = vault_root.resolve()
    active_layout = layout or load_preset_layout(detect_vault_preset(resolved_root))
    archives_rel = (resolve_role_path(active_layout, "archives") or "4-archives").strip("/")
    projects_rel = (resolve_role_path(active_layout, "projects") or "1-projects").strip("/")
    daily_plans_rel = (resolve_role_path(active_layout, "dailyPlans") or "2-areas/daily-plans").strip("/")

    clean_rel = target_rel.strip().strip("/").replace("\\", "/")
    src_path = (resolved_root / clean_rel).resolve()
    stamp_date = archived_date or dt.date.today().isoformat()

    if not src_path.exists():
        return ArchiveResult(str(resolved_root), "archive", clean_rel, "", None, False, f"Source '{clean_rel}' does not exist.")

    rel_parts = Path(clean_rel).parts
    if not allow_area_archive:
        if clean_rel == daily_plans_rel or clean_rel.startswith(f"{daily_plans_rel}/"):
            return ArchiveResult(
                str(resolved_root),
                "archive",
                clean_rel,
                "",
                None,
                False,
                f"Daily plans under {daily_plans_rel}/ stay in place unless explicitly retired.",
            )
        if _MOC_FILENAME_RE.match(src_path.name) and src_path.name.startswith("00-"):
            return ArchiveResult(
                str(resolved_root),
                "archive",
                clean_rel,
                "",
                None,
                False,
                "L0 Maps of Content stay active unless the entire collection is explicitly retired.",
            )

    archives_dir = resolved_root / archives_rel
    archives_dir.mkdir(parents=True, exist_ok=True)

    # Case 1: Intact Project directory -> <archives_rel>/<project-folder>/
    if src_path.is_dir():
        proj_parts = Path(projects_rel).parts
        if len(rel_parts) != len(proj_parts) + 1 or rel_parts[: len(proj_parts)] != proj_parts:
            return ArchiveResult(
                str(resolved_root),
                "archive",
                clean_rel,
                "",
                None,
                False,
                f"Only top-level {projects_rel}/<project-folder>/ directories archive as intact folder bundles.",
            )
        dst_proj = archives_dir / src_path.name
        dst_rel = f"{archives_rel}/{src_path.name}"
        if dst_proj.exists():
            return ArchiveResult(
                str(resolved_root),
                "archive",
                clean_rel,
                dst_rel,
                None,
                False,
                f"Archive destination '{dst_rel}' already exists; halting to prevent merge corruption.",
            )
        pairs: list[tuple[Path, Path]] = []
        for dirpath, dirnames, filenames in os.walk(src_path):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            for fname in sorted(filenames):
                f_src = Path(dirpath) / fname
                rel_inside = f_src.relative_to(src_path)
                pairs.append((f_src, dst_proj / rel_inside))

        batch = execute_file_operations(
            operation="archive",
            pairs=pairs,
            active_root=resolved_root,
            is_vault_root=True,
            repair_links=True,
        )
        if not batch.passed:
            return ArchiveResult(str(resolved_root), "archive", clean_rel, dst_rel, None, False, "; ".join(batch.errors))

        proj_index = dst_proj / "project-index.md"
        if proj_index.is_file():
            stamped = _stamp_archive_frontmatter(
                proj_index.read_text(encoding="utf-8"),
                archived=stamp_date,
                archived_from=clean_rel,
                reason=reason,
            )
            proj_index.write_text(stamped, encoding="utf-8")

        for dirpath, _, _ in os.walk(src_path, topdown=False):
            p_dir = Path(dirpath)
            if p_dir.is_dir() and not any(p_dir.iterdir()):
                p_dir.rmdir()
        return ArchiveResult(str(resolved_root), "archive", clean_rel, dst_rel, None, True)

    # Case 2: Individual Markdown note -> flat 4-archives/<note>.md
    dst_flat = archives_dir / src_path.name
    if src_path.suffix.lower() == ".md":
        batch = execute_file_operations(
            operation="archive",
            pairs=[(src_path, dst_flat)],
            active_root=resolved_root,
            is_vault_root=True,
            repair_links=True,
        )
        if not batch.passed:
            return ArchiveResult(str(resolved_root), "archive", clean_rel, "", None, False, "; ".join(batch.errors))
        # Determine actual resolved destination (in case collision suffix -2 was applied)
        final_dst = dst_flat
        if not final_dst.is_file():
            matches = sorted(archives_dir.glob(f"{src_path.stem}-*{src_path.suffix}"))
            if matches:
                final_dst = matches[-1]
        stamped_note = _stamp_archive_frontmatter(
            final_dst.read_text(encoding="utf-8"),
            archived=stamp_date,
            archived_from=clean_rel,
            reason=reason,
        )
        final_dst.write_text(stamped_note, encoding="utf-8")
        return ArchiveResult(
            str(resolved_root),
            "archive",
            clean_rel,
            final_dst.relative_to(resolved_root).as_posix(),
            None,
            True,
        )

    # Case 3: Native Source Record (.eml, .ics, binary/transcript) -> untouched bytes + companion metadata
    payload_sha = hashlib.sha256(src_path.read_bytes()).hexdigest()
    batch = execute_file_operations(
        operation="archive",
        pairs=[(src_path, dst_flat)],
        active_root=resolved_root,
        is_vault_root=True,
        repair_links=True,
    )
    if not batch.passed:
        return ArchiveResult(str(resolved_root), "archive", clean_rel, "", None, False, "; ".join(batch.errors))
    ext_slug = src_path.suffix.lstrip(".").lower() or "raw"
    companion_name = f"{src_path.stem}-{ext_slug}-archive-metadata.md"
    companion_path = archives_dir / companion_name
    companion_path.write_text(
        "---\n"
        "type: archive-companion\n"
        "document-maturity: established\n"
        f"archived: {stamp_date}\n"
        f"archived-from: {clean_rel}\n"
        f"archive-reason: {reason}\n"
        f"payload-file: {dst_flat.name}\n"
        f"payload-sha256: {payload_sha}\n"
        "---\n\n"
        f"# Archive Provenance: {dst_flat.name}\n\n"
        f"Companion metadata for immutable archived `Source Record` [{dst_flat.name}]({dst_flat.name}).\n",
        encoding="utf-8",
    )
    _cleanup_empty_dirs(src_path.parent, resolved_root / rel_parts[0])
    return ArchiveResult(
        str(resolved_root),
        "archive",
        clean_rel,
        dst_flat.relative_to(resolved_root).as_posix(),
        companion_path.relative_to(resolved_root).as_posix(),
        True,
    )


def reactivate_item(
    vault_root: Path,
    archived_rel: str,
    destination_rel: str,
    *,
    reactivated_date: str | None = None,
) -> ArchiveResult:
    """Reactivate an archived project or note into an active PARA destination with dated body history."""
    resolved_root = vault_root.resolve()
    clean_src = archived_rel.strip().strip("/").replace("\\", "/")
    clean_dst = destination_rel.strip().strip("/").replace("\\", "/")
    src_path = (resolved_root / clean_src).resolve()
    dst_path = (resolved_root / clean_dst).resolve()
    stamp_date = reactivated_date or dt.date.today().isoformat()

    if not src_path.exists():
        return ArchiveResult(str(resolved_root), "reactivate", clean_src, clean_dst, None, False, f"Archived item '{clean_src}' not found.")

    if src_path.is_dir():
        if dst_path.exists():
            return ArchiveResult(str(resolved_root), "reactivate", clean_src, clean_dst, None, False, f"Destination '{clean_dst}' already exists.")
        pairs: list[tuple[Path, Path]] = []
        for dirpath, dirnames, filenames in os.walk(src_path):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            for fname in sorted(filenames):
                f_src = Path(dirpath) / fname
                pairs.append((f_src, dst_path / f_src.relative_to(src_path)))
        batch = execute_file_operations(
            operation="move",
            pairs=pairs,
            active_root=resolved_root,
            is_vault_root=True,
            repair_links=True,
        )
        if not batch.passed:
            return ArchiveResult(str(resolved_root), "reactivate", clean_src, clean_dst, None, False, "; ".join(batch.errors))
        proj_idx = dst_path / "project-index.md"
        if proj_idx.is_file():
            proj_idx.write_text(
                _clear_archive_frontmatter_to_history(proj_idx.read_text(encoding="utf-8"), reactivated_date=stamp_date),
                encoding="utf-8",
            )
        for dirpath, _, _ in os.walk(src_path, topdown=False):
            p_dir = Path(dirpath)
            if p_dir.is_dir() and not any(p_dir.iterdir()):
                p_dir.rmdir()
        return ArchiveResult(str(resolved_root), "reactivate", clean_src, clean_dst, None, True)

    target_file = dst_path / src_path.name if dst_path.is_dir() else dst_path
    batch = execute_file_operations(
        operation="move",
        pairs=[(src_path, target_file)],
        active_root=resolved_root,
        is_vault_root=True,
        repair_links=True,
    )
    if not batch.passed:
        return ArchiveResult(str(resolved_root), "reactivate", clean_src, clean_dst, None, False, "; ".join(batch.errors))
    if target_file.suffix.lower() == ".md" and target_file.is_file():
        target_file.write_text(
            _clear_archive_frontmatter_to_history(target_file.read_text(encoding="utf-8"), reactivated_date=stamp_date),
            encoding="utf-8",
        )
    return ArchiveResult(
        str(resolved_root),
        "reactivate",
        clean_src,
        target_file.relative_to(resolved_root).as_posix(),
        None,
        True,
    )
