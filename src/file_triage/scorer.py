"""Responsibility: Inspect unfiled captures and score candidate destinations across a spanning-tree VaultLayout.
Public interface:
+-- FileSignals
+-- TriageCandidate
+-- extract_file_signals(file_path, vault_root)
+-- load_active_vault_layout(vault_root, preset_override, user_home, repo_root)
`-- score_candidates(signals, layout, vault_root)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from manage_vault.frontmatter_rules import parse_markdown_frontmatter
from manage_vault.vault_schema import (
    VaultFolderNode,
    VaultLayout,
    detect_vault_preset,
    load_preset_layout,
    resolve_node_path,
    resolve_role_path,
)
from manage_vault.vaults_namespace import resolve_active_vault

_DATE_PREFIX_RE = re.compile(r"^(\d{4})[.-](\d{2})[.-](\d{2})(?:[-_\s]|$)")
_ICS_DTSTART_RE = re.compile(r"^DTSTART(?:;[^:]+)?:(\d{4})(\d{2})(\d{2})", re.M)
_FM_DATE_RE = re.compile(r"(\d{4})[.-](\d{2})[.-](\d{2})")
_ACTION_LINE_RE = re.compile(r"^\s*(?:-\s*\[\s*\]\s+.+|(?:TODO|Action):\s*.+)$", re.I | re.M)
_RAW_BINARY_EXTS = frozenset({".eml", ".ics", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".docx", ".xlsx", ".pptx", ".mp3", ".mp4", ".wav", ".zip"})


@dataclass(frozen=True)
class FileSignals:
    """Extracted classification signals for a single unfiled capture."""

    path: Path
    extension: str
    is_markdown: bool
    preserve_raw_bytes: bool
    filing_hint: str | None
    context_note: str | None
    record_kind: str | None
    true_date: str | None
    keywords: tuple[str, ...]
    candidate_actions: tuple[str, ...]


@dataclass(frozen=True)
class TriageCandidate:
    """Scored candidate destination inside vault_root."""

    node_id: str
    relative_dir: str
    score: int
    reasons: tuple[str, ...]
    preserve_raw_bytes: bool
    node_kind: str


def _slugify_kebab(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", raw.strip().lower()).strip("-")
    return cleaned or "untitled"


def load_active_vault_layout(
    vault_root: Path,
    *,
    preset_override: str | None = None,
    user_home: Path | None = None,
    repo_root: Path | None = None,
) -> VaultLayout:
    """Resolve the active spanning-tree VaultLayout via 4-layer precedence."""
    if preset_override:
        return load_preset_layout(preset_override)
    binding = resolve_active_vault(
        user_home=user_home or Path.home(),
        repo_root=repo_root,
        explicit_vault_root=vault_root,
        explicit_preset=preset_override,
    )
    return binding.layout


def extract_file_signals(file_path: Path, vault_root: Path | None = None) -> FileSignals:
    """Extract frontmatter hints, extension cues, true creation/event date, and body terms."""
    ext = file_path.suffix.lower()
    is_md = ext in {".md", ".markdown"}
    preserve_raw = ext in _RAW_BINARY_EXTS
    filing_hint: str | None = None
    context_note: str | None = None
    record_kind: str | None = None
    true_date: str | None = None
    terms: set[str] = set()
    actions: list[str] = []

    stem_match = _DATE_PREFIX_RE.match(file_path.stem)
    if stem_match:
        true_date = f"{stem_match.group(1)}.{stem_match.group(2)}.{stem_match.group(3)}"
    for tok in re.split(r"[^a-zA-Z0-9]+", file_path.stem.lower()):
        if len(tok) >= 3:
            terms.add(tok)

    if is_md:
        raw_text = file_path.read_text(encoding="utf-8-sig", errors="replace")
        fm, body = parse_markdown_frontmatter(raw_text)
        if fm:
            filing_hint = (fm.get("filing-hint") or fm.get("filing-destination") or "").strip() or None
            context_note = (fm.get("context") or "").strip() or None
            record_kind = (fm.get("type") or "").strip().lower() or None
            if not true_date:
                for dk in ("date", "created", "event-date"):
                    d_val = fm.get(dk, "")
                    dm = _FM_DATE_RE.search(d_val)
                    if dm:
                        true_date = f"{dm.group(1)}.{dm.group(2)}.{dm.group(3)}"
                        break
        for tok in re.findall(r"[a-zA-Z][a-zA-Z0-9-]{2,}", body.lower()):
            terms.add(tok)
        actions = list(dict.fromkeys(m.group(0).strip() for m in _ACTION_LINE_RE.finditer(body)))
    elif ext == ".ics":
        raw_text = file_path.read_text(encoding="utf-8-sig", errors="replace")
        dm = _ICS_DTSTART_RE.search(raw_text)
        if dm and not true_date:
            true_date = f"{dm.group(1)}.{dm.group(2)}.{dm.group(3)}"
        terms.update({"calendar", "event", "invite", "ics"})
    elif ext == ".eml":
        terms.update({"email", "message", "eml", "thread"})
    elif ext == ".pdf":
        terms.update({"document", "pdf", "reference"})

    if vault_root is not None and (vault_root / "3-resources/glossary/glossary.md").is_file():
        terms.add("glossary-available")

    return FileSignals(
        path=file_path,
        extension=ext,
        is_markdown=is_md,
        preserve_raw_bytes=preserve_raw,
        filing_hint=filing_hint,
        context_note=context_note,
        record_kind=record_kind,
        true_date=true_date,
        keywords=tuple(sorted(terms)),
        candidate_actions=tuple(actions),
    )


def _iter_tree_ordered(layout: VaultLayout) -> list[VaultFolderNode]:
    by_parent: dict[str | None, list[VaultFolderNode]] = {}
    for node in layout.folders:
        by_parent.setdefault(node.parent_id, []).append(node)
    ordered: list[VaultFolderNode] = []

    def _walk(parent_id: str | None) -> None:
        for child in sorted(by_parent.get(parent_id, []), key=lambda n: (n.order, n.id)):
            ordered.append(child)
            _walk(child.id)

    _walk(None)
    return ordered


def _resolve_direct_hint(vault_root: Path, hint: str, layout: VaultLayout) -> str | None:
    cleaned = hint.strip().strip("/").replace("\\", "/")
    if not cleaned:
        return None
    inbox_rel = resolve_role_path(layout, "inbox") or ""
    archives_rel = resolve_role_path(layout, "archives") or ""
    top_roots = [
        p for n in layout.folders
        if n.parent_id is None and n.node_kind == "static"
        for p in (resolve_node_path(layout, n.id),)
        if p and p != inbox_rel
    ]
    if any(cleaned == r or cleaned.startswith(f"{r}/") for r in top_roots):
        return cleaned
    for root_seg in top_roots:
        if root_seg == archives_rel:
            continue
        cand = vault_root / root_seg / cleaned
        if cand.is_dir():
            return f"{root_seg}/{cleaned}"
    for node in _iter_tree_ordered(layout):
        rel = resolve_node_path(layout, node.id)
        if not rel or rel == inbox_rel or rel == archives_rel:
            continue
        if cleaned.lower() in {node.id.lower(), (node.segment or "").lower()}:
            return rel
    return None


def score_candidates(signals: FileSignals, layout: VaultLayout, vault_root: Path) -> list[TriageCandidate]:
    """Score candidate vault destination folders in spanning-tree order."""
    inbox_rel = resolve_role_path(layout, "inbox") or ""
    archives_rel = resolve_role_path(layout, "archives") or ""
    candidates: list[TriageCandidate] = []

    if signals.filing_hint:
        direct_rel = _resolve_direct_hint(vault_root, signals.filing_hint, layout)
        if direct_rel:
            candidates.append(
                TriageCandidate(
                    node_id="explicit-hint",
                    relative_dir=direct_rel,
                    score=100,
                    reasons=(f"filing-hint:{signals.filing_hint}",),
                    preserve_raw_bytes=signals.preserve_raw_bytes,
                    node_kind="static",
                )
            )
            return candidates

    kw_set = set(signals.keywords)
    for node in _iter_tree_ordered(layout):
        if node.node_kind != "static":
            continue
        rel = resolve_node_path(layout, node.id)
        if not rel or rel == inbox_rel or rel == archives_rel:
            continue
        if any(ex.lower() in kw_set for ex in node.exclude_when):
            continue
        score = 0
        reasons: list[str] = []

        if signals.extension == ".ics" and (node.id == layout.roles.get("calendar") or "calendar" in node.id):
            score += 80
            reasons.append("ext:.ics->calendar")
        elif signals.extension == ".eml" and (node.id == layout.roles.get("email") or "email" in node.id):
            score += 80
            reasons.append("ext:.eml->email")
        elif signals.extension == ".pdf" and node.id in {"documents", "resources"}:
            score += 65
            reasons.append(f"ext:.pdf->{node.id}")
        elif signals.record_kind == "daily-plan" and node.id == layout.roles.get("dailyPlans"):
            score += 90
            reasons.append("type:daily-plan")
        elif signals.is_markdown and node.id in {"notes", "resources"} and not reasons:
            score += 15
            reasons.append(f"markdown-tiebreak->{node.id}")

        for sig in node.content_signals:
            if sig.lower() in kw_set:
                score += 25
                reasons.append(f"signal:{sig}")

        purpose_tokens = set(re.findall(r"[a-z]{4,}", node.purpose.lower()))
        overlap = sorted(purpose_tokens & kw_set)
        if overlap:
            score += min(30, 10 * len(overlap))
            reasons.append(f"purpose:{','.join(overlap[:3])}")

        if score > 0:
            candidates.append(
                TriageCandidate(
                    node_id=node.id,
                    relative_dir=rel,
                    score=score,
                    reasons=tuple(reasons),
                    preserve_raw_bytes=signals.preserve_raw_bytes or node.preserve_raw_bytes,
                    node_kind=node.node_kind,
                )
            )

    candidates.sort(key=lambda c: (-c.score, c.relative_dir))
    return candidates
