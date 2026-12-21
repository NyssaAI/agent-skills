"""Responsibility: Plan and execute link-safe lowercase kebab-case folder renames inside vault_root via file_operations.
Public interface:
+-- CaseFixReport
+-- fix_folder_casing(vault_root, apply)
+-- plan_folder_case_fixes(vault_root, ignored_dot_dirs)
`-- to_kebab_slug(name)
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re

from file_operations.executor import execute_file_operations
from manage_vault.naming_rules import is_valid_dir_name

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_DEFAULT_IGNORED = frozenset({".temp", ".git", ".obsidian", ".trash", ".nyssa-ai"})


@dataclass(frozen=True)
class CaseFixReport:
    """Dry-run or applied link-safe folder casing repair summary."""

    vault_root: str
    applied: bool
    planned_renames: tuple[tuple[str, str], ...]
    renamed_count: int
    errors: tuple[str, ...] = ()


def to_kebab_slug(name: str) -> str:
    """Convert an arbitrary folder name into a lowercase kebab-case slug."""
    cleaned = _NON_ALNUM_RE.sub("-", name.strip().lower()).strip("-")
    return cleaned or "folder"


def plan_folder_case_fixes(
    vault_root: Path,
    *,
    ignored_dot_dirs: frozenset[str] = _DEFAULT_IGNORED,
) -> tuple[tuple[str, str], ...]:
    """Discover non-kebab directories deepest-first and return (source_rel, target_rel) pairs."""
    resolved = vault_root.resolve()
    pairs: list[tuple[str, str]] = []
    for dirpath, dirnames, _ in os.walk(resolved, topdown=False):
        cur = Path(dirpath)
        rel_cur = cur.relative_to(resolved)
        if any(part.startswith(".") or part in ignored_dot_dirs for part in rel_cur.parts):
            continue
        for dname in sorted(dirnames):
            if dname.startswith(".") or dname in ignored_dot_dirs:
                continue
            if is_valid_dir_name(dname):
                continue
            src_rel = (rel_cur / dname).as_posix() if rel_cur != Path(".") else dname
            slug = to_kebab_slug(dname)
            dst_rel = (rel_cur / slug).as_posix() if rel_cur != Path(".") else slug
            if src_rel != dst_rel:
                pairs.append((src_rel, dst_rel))
    return tuple(pairs)


def fix_folder_casing(
    vault_root: Path,
    *,
    apply: bool = False,
    ignored_dot_dirs: frozenset[str] = _DEFAULT_IGNORED,
) -> CaseFixReport:
    """Preview or apply link-safe kebab-case folder renames via file_operations.executor."""
    resolved = vault_root.resolve()
    planned = plan_folder_case_fixes(resolved, ignored_dot_dirs=ignored_dot_dirs)
    if not apply or not planned:
        return CaseFixReport(str(resolved), False, planned, 0, ())

    errors: list[str] = []
    renamed = 0
    for src_rel, dst_rel in planned:
        src_path = resolved / src_rel
        dst_path = resolved / dst_rel
        if not src_path.exists():
            continue
        pairs: list[tuple[Path, Path]] = []
        for dp, dnames, fnames in os.walk(src_path):
            dnames[:] = sorted(d for d in dnames if not d.startswith("."))
            for fn in sorted(fnames):
                f_src = Path(dp) / fn
                pairs.append((f_src, dst_path / f_src.relative_to(src_path)))
        if pairs:
            batch = execute_file_operations(
                operation="move",
                pairs=pairs,
                active_root=resolved,
                is_vault_root=True,
                repair_links=True,
                dry_run=False,
            )
            if batch.errors:
                errors.extend(batch.errors)
                continue
            for dp, _, _ in os.walk(src_path, topdown=False):
                p_dir = Path(dp)
                if p_dir.is_dir() and not any(p_dir.iterdir()):
                    p_dir.rmdir()
            renamed += 1
        elif not dst_path.exists():
            src_path.rename(dst_path)
            renamed += 1
    return CaseFixReport(str(resolved), True, planned, renamed, tuple(errors))
