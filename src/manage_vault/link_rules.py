"""Responsibility: Audit PARA vault relative Markdown links, wikilinks, heading anchors, and unlinked orphan notes.
Public interface:
`-- check_vault_links(vault_root, findings)
"""

from __future__ import annotations

import os
from pathlib import Path
import re

from manage_vault.vault_finding import VaultFinding
from manage_vault.vault_report import REQUIRED_TOP_LEVEL_DIRS

_FENCE_RE = re.compile(r"^(?:`{3,}|~{3,}).*?^(?:`{3,}|~{3,})[ \t]*$", re.M | re.S)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")
_WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(#[^\]|]+)?(?:\|[^\]]+)?\]\]")
_HEADING_RE = re.compile(r"^#{1,6}\s+(.+)$", re.M)


def _slugify_heading(raw_heading: str) -> str:
    cleaned = re.sub(r"[`*_~]", "", raw_heading.strip().lower())
    cleaned = re.sub(r"[^a-z0-9\s\-]", "", cleaned)
    return re.sub(r"\s+", "-", cleaned).strip("-")


def _strip_code_regions(text: str) -> str:
    without_fences = _FENCE_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    return _INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), without_fences)


def _heading_slugs(md_path: Path, cache: dict[Path, set[str]]) -> set[str]:
    if md_path in cache:
        return cache[md_path]
    text = md_path.read_text(encoding="utf-8", errors="ignore")
    slugs = {_slugify_heading(m.group(1)) for m in _HEADING_RE.finditer(_strip_code_regions(text))}
    cache[md_path] = slugs
    return slugs


def _is_exempt_orphan(rel_posix: str, inbox_rel: str = "0-inbox", daily_plans_rel: str = "2-areas/daily-plans") -> bool:
    parts = Path(rel_posix).parts
    fname = parts[-1]
    inbox_top = Path(inbox_rel).parts[0] if inbox_rel else ""
    dp_norm = daily_plans_rel.strip("/")
    if (inbox_top and parts[0] == inbox_top) or (dp_norm and rel_posix.startswith(f"{dp_norm}/")) or "daily-plans" in parts:
        return True
    if fname.startswith("00-") or fname in {"glossary.md", "project-index.md"}:
        return True
    return False


def check_vault_links(
    vault_root: Path,
    findings: list[VaultFinding],
    *,
    check_orphans: bool = True,
    top_dirs: tuple[str, ...] | None = None,
    inbox_rel: str = "0-inbox",
    daily_plans_rel: str = "2-areas/daily-plans",
) -> None:
    """Detect broken relative links, broken wikilinks, missing anchors, and orphan notes across vault_root."""
    resolved_root = vault_root.resolve()
    all_md: list[Path] = []
    by_stem: dict[str, list[Path]] = {}
    heading_cache: dict[Path, set[str]] = {}

    for top_dir in (top_dirs if top_dirs is not None else REQUIRED_TOP_LEVEL_DIRS):
        top_path = resolved_root / top_dir
        if not top_path.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(top_path):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            for fname in sorted(filenames):
                if fname.startswith("."):
                    continue
                full = (Path(dirpath) / fname).resolve()
                if fname.lower().endswith(".md"):
                    all_md.append(full)
                    by_stem.setdefault(full.stem.lower(), []).append(full)

    referenced: set[Path] = set()

    for md_file in all_md:
        rel_posix = md_file.relative_to(resolved_root).as_posix()
        scanned = _strip_code_regions(md_file.read_text(encoding="utf-8", errors="ignore"))

        for match in _MD_LINK_RE.finditer(scanned):
            raw_target = match.group(1).strip()
            if not raw_target or raw_target.startswith(("#", "/", "mailto:", "tel:")) or "://" in raw_target:
                continue
            if "#" in raw_target:
                path_part, anchor_part = raw_target.split("#", 1)
            else:
                path_part, anchor_part = raw_target, ""
            if not path_part:
                continue
            resolved_target = (md_file.parent / path_part).resolve()
            if not resolved_target.exists():
                findings.append(
                    VaultFinding(
                        "PARA-LINK-BROKEN",
                        "error",
                        rel_posix,
                        f"Broken relative link target '{raw_target}'.",
                        "Repair or remove the broken relative link.",
                    )
                )
            else:
                referenced.add(resolved_target)
                if anchor_part and resolved_target.suffix.lower() == ".md":
                    want_slug = _slugify_heading(anchor_part)
                    if want_slug and want_slug not in _heading_slugs(resolved_target, heading_cache):
                        findings.append(
                            VaultFinding(
                                "PARA-LINK-ANCHOR",
                                "error",
                                rel_posix,
                                f"Missing heading anchor '#{anchor_part}' in '{path_part}'.",
                                "Update the link fragment to match an existing heading.",
                            )
                        )

        for wmatch in _WIKILINK_RE.finditer(scanned):
            raw_page = wmatch.group(1).strip()
            if not raw_page:
                continue
            if "/" in raw_page:
                cand = (resolved_root / (raw_page if raw_page.endswith(".md") else f"{raw_page}.md")).resolve()
                matches = [cand] if cand.is_file() else []
            else:
                matches = by_stem.get(Path(raw_page).stem.lower(), [])
            if not matches:
                findings.append(
                    VaultFinding(
                        "PARA-LINK-BROKEN",
                        "error",
                        rel_posix,
                        f"Broken wikilink target '[[{raw_page}]]'.",
                        "Create the target note or update the wikilink stem.",
                    )
                )
            else:
                for hit in matches:
                    referenced.add(hit)

    if check_orphans:
        for md_file in all_md:
            rel_posix = md_file.relative_to(resolved_root).as_posix()
            if _is_exempt_orphan(rel_posix):
                continue
            if md_file not in referenced:
                findings.append(
                    VaultFinding(
                        "PARA-LINK-ORPHAN",
                        "warning",
                        rel_posix,
                        f"Unlinked orphan note '{rel_posix}' is not referenced by any index or peer note.",
                        "Link this note from a Map of Content, project index, or peer note.",
                    )
                )
