"""Responsibility: Repair relative Markdown links and wikilinks across moves and copies while preserving UUID HTML anchors and fenced code.
Public interface:
+-- LinkRepairReport
+-- LinkRewriteEntry
`-- repair_markdown_links(scan_root, path_moves)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import os
from pathlib import Path
import re
import urllib.parse

_IGNORED_DIRS = frozenset({".git", ".temp", ".nyssa-ai", "__pycache__", ".pytest_cache", "node_modules"})
_FENCE_RE = re.compile(r"^(?:`{3,}|~{3,}).*?^(?:`{3,}|~{3,})[ \t]*$", re.M | re.S)
_MD_LINK_RE = re.compile(r"(!?\[[^\]]*\])\(([^)\s]+)\)")
_WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(#[^\]|]+)?(\|[^\]]+)?\]\]")
_ANCHOR_COMMENT_RE = re.compile(r"<!--\s*(?:ref|id):\s*[0-9a-fA-F\-]{8,}\s*-->")


@dataclass(frozen=True)
class LinkRewriteEntry:
    """Record of one rewritten Markdown link or wikilink."""

    file_path: str
    old_target: str
    new_target: str
    line: int


@dataclass(frozen=True)
class LinkRepairReport:
    """Summary of repaired links and preserved UUID reference anchors."""

    modified_files: tuple[str, ...]
    rewrites: tuple[LinkRewriteEntry, ...]
    preserved_anchor_count: int


def _rel_posix(target: Path, base_dir: Path) -> str:
    return Path(os.path.relpath(target, base_dir)).as_posix()


def _is_external_target(raw_target: str) -> bool:
    if raw_target.startswith(("#", "/", "mailto:", "tel:")):
        return True
    return "://" in raw_target


def _iter_markdown_files(scan_root: Path) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(scan_root):
        dirnames[:] = sorted(d for d in dirnames if d not in _IGNORED_DIRS)
        for fname in sorted(filenames):
            if fname.lower().endswith(".md"):
                found.append((Path(dirpath) / fname).resolve())
    return found


def _fenced_spans(text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in _FENCE_RE.finditer(text)]


def _in_spans(offset: int, spans: list[tuple[int, int]]) -> bool:
    return any(start <= offset < end for start, end in spans)


def repair_markdown_links(
    scan_root: Path,
    path_moves: Mapping[Path, Path],
    *,
    is_copy: bool = False,
    dry_run: bool = False,
) -> LinkRepairReport:
    """Rewrite relative Markdown links and wikilinks affected by moved or copied files."""
    if not path_moves:
        return LinkRepairReport(modified_files=(), rewrites=(), preserved_anchor_count=0)

    resolved_root = scan_root.resolve()
    forward_map: dict[Path, Path] = {src.resolve(): dst.resolve() for src, dst in path_moves.items()}
    reverse_map: dict[Path, Path] = {dst: src for src, dst in forward_map.items()}
    stem_moves: dict[str, Path] = {src.stem: dst for src, dst in forward_map.items() if src.stem != dst.stem}
    qual_moves: dict[str, tuple[str, str]] = {}
    for src_abs, dst_abs in forward_map.items():
        try:
            s_rel = src_abs.relative_to(resolved_root).as_posix()
            d_rel = dst_abs.relative_to(resolved_root).as_posix()
        except ValueError:
            continue
        s_no_ext = s_rel[:-3] if s_rel.lower().endswith(".md") else s_rel
        d_no_ext = d_rel[:-3] if d_rel.lower().endswith(".md") else d_rel
        qual_moves[s_no_ext] = (d_no_ext, d_rel)
        qual_moves[s_rel] = (d_no_ext, d_rel)

    md_files = _iter_markdown_files(resolved_root)
    modified: list[str] = []
    rewrites: list[LinkRewriteEntry] = []
    anchor_total = 0

    for md_file in md_files:
        if is_copy and md_file not in reverse_map:
            continue

        original_text = md_file.read_text(encoding="utf-8")
        anchors_before = _ANCHOR_COMMENT_RE.findall(original_text)
        anchor_total += len(anchors_before)
        fences = _fenced_spans(original_text)

        origin_dir = reverse_map[md_file].parent if md_file in reverse_map else md_file.parent
        current_dir = md_file.parent

        def _replace_md_link(match: re.Match[str]) -> str:
            if _in_spans(match.start(), fences):
                return match.group(0)
            prefix = match.group(1)
            full_target = match.group(2)
            if _is_external_target(full_target):
                return match.group(0)
            if "#" in full_target:
                path_part, frag = full_target.split("#", 1)
                frag_suffix = f"#{frag}"
            else:
                path_part = full_target
                frag_suffix = ""
            if not path_part:
                return match.group(0)

            old_abs = (origin_dir / path_part).resolve()
            if old_abs not in forward_map and "%" in path_part:
                old_abs = (origin_dir / urllib.parse.unquote(path_part)).resolve()
            if not is_copy and old_abs in forward_map:
                new_abs = forward_map[old_abs]
            elif md_file in reverse_map:
                new_abs = forward_map.get(old_abs, old_abs) if not is_copy else old_abs
            else:
                return match.group(0)

            new_rel = _rel_posix(new_abs, current_dir) + frag_suffix
            if new_rel == full_target:
                return match.group(0)
            line_no = original_text.count("\n", 0, match.start()) + 1
            rewrites.append(
                LinkRewriteEntry(
                    file_path=md_file.relative_to(resolved_root).as_posix(),
                    old_target=full_target,
                    new_target=new_rel,
                    line=line_no,
                )
            )
            return f"{prefix}({new_rel})"

        updated_text = _MD_LINK_RE.sub(_replace_md_link, original_text)

        if not is_copy and (stem_moves or qual_moves):
            fences_after = _fenced_spans(updated_text)

            def _replace_wikilink(match: re.Match[str]) -> str:
                if _in_spans(match.start(), fences_after):
                    return match.group(0)
                raw_page = match.group(1).strip()
                frag = match.group(2) or ""
                alias = match.group(3) or ""
                norm_page = raw_page.replace("\\", "/")
                new_target_page: str | None = None
                if "/" in norm_page and norm_page in qual_moves:
                    d_no_ext, d_rel = qual_moves[norm_page]
                    new_target_page = d_rel if norm_page.lower().endswith(".md") else d_no_ext
                else:
                    page_name = Path(norm_page).stem
                    if page_name in stem_moves:
                        new_target_page = stem_moves[page_name].stem
                if new_target_page is None or new_target_page == raw_page:
                    return match.group(0)
                line_no = updated_text.count("\n", 0, match.start()) + 1
                rewrites.append(
                    LinkRewriteEntry(
                        file_path=md_file.relative_to(resolved_root).as_posix(),
                        old_target=f"[[{raw_page}{frag}{alias}]]",
                        new_target=f"[[{new_target_page}{frag}{alias}]]",
                        line=line_no,
                    )
                )
                return f"[[{new_target_page}{frag}{alias}]]"

            updated_text = _WIKILINK_RE.sub(_replace_wikilink, updated_text)

        if updated_text != original_text:
            anchors_after = _ANCHOR_COMMENT_RE.findall(updated_text)
            if anchors_before != anchors_after:
                raise RuntimeError(f"UUID reference anchor mismatch prevented in '{md_file}'.")
            modified.append(md_file.relative_to(resolved_root).as_posix())
            if not dry_run:
                md_file.write_bytes(updated_text.encode("utf-8"))

    return LinkRepairReport(
        modified_files=tuple(modified),
        rewrites=tuple(rewrites),
        preserved_anchor_count=anchor_total,
    )
