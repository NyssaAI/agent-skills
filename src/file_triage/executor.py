"""Responsibility: Execute approved file-triage plans with hash-verified moves, payload preservation, and MOC sync.
Public interface:
+-- TriageExecutionResult
`-- apply_triage(source_dir, vault_root, copy_mode, allow_new_folders, preset_override, user_home, repo_root)
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import shutil

from file_operations.executor import execute_file_operations
from file_triage.planner import TriageBatchPlan, TriageItemPlan, plan_triage
from file_triage.scorer import load_active_vault_layout
from manage_vault.frontmatter_rules import parse_markdown_frontmatter
from manage_vault.moc_indexer import sync_mocs

_INBOX_INTENT_KEYS = ("filing-hint", "filing-destination", "context")
_FM_BLOCK_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.S)


@dataclass(frozen=True)
class TriageExecutionResult:
    """Execution receipt for a completed or dry-run file-triage run."""

    plan: TriageBatchPlan
    dry_run: bool
    applied_count: int
    held_count: int
    outcomes: tuple[dict[str, object], ...]
    mocs_updated: tuple[str, ...]
    journal_path: str | None = None


def _sha256_bytes(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fold_inbox_fields(raw_text: str) -> str:
    fm, body = parse_markdown_frontmatter(raw_text)
    if fm is None:
        return raw_text
    notes: list[str] = []
    if fm.get("filing-hint"):
        notes.append(f"- **Filing hint**: {fm['filing-hint']}")
    if fm.get("context"):
        notes.append(f"- **Capture context**: {fm['context']}")
    if not any(k in fm for k in _INBOX_INTENT_KEYS):
        return raw_text
    match = _FM_BLOCK_RE.match(raw_text)
    if not match:
        return raw_text
    kept_lines = [
        ln for ln in match.group(1).splitlines()
        if not any(re.match(rf"^\s*{re.escape(k)}\s*:", ln) for k in _INBOX_INTENT_KEYS)
    ]
    clean_body = body.strip()
    if notes:
        note_block = "## Capture Context\n\n" + "\n".join(notes)
        clean_body = f"{clean_body}\n\n{note_block}".strip() if clean_body else note_block
    if kept_lines:
        return "---\n" + "\n".join(kept_lines) + "\n---\n\n" + clean_body + "\n"
    return clean_body + "\n"


def apply_triage(
    source_dir: Path | None,
    vault_root: Path,
    *,
    dry_run: bool = False,
    copy_mode: bool = False,
    allow_new_folders: bool = False,
    preset_override: str | None = None,
    user_home: Path | None = None,
    repo_root: Path | None = None,
) -> TriageExecutionResult:
    """Execute a file-triage plan (move by default; optional --copy for external folders)."""
    resolved_vault = vault_root.resolve()
    plan = plan_triage(
        source_dir,
        resolved_vault,
        copy_mode=copy_mode,
        preset_override=preset_override,
        user_home=user_home,
        repo_root=repo_root,
    )
    if dry_run:
        return TriageExecutionResult(
            plan=plan,
            dry_run=True,
            applied_count=0,
            held_count=len(plan.items),
            outcomes=tuple(
                {
                    "source": it.source,
                    "status": "planned" if it.action in {"move", "copy"} else "held",
                    "destination": it.proposed_destination,
                    "action": it.action,
                    "reason": it.reason,
                    "candidate_actions": list(it.candidate_actions),
                }
                for it in plan.items
            ),
            mocs_updated=(),
            journal_path=None,
        )

    outcomes: list[dict[str, object]] = []
    move_pairs: list[tuple[Path, Path]] = []
    copy_pairs: list[tuple[Path, Path]] = []
    md_post_fold: list[Path] = []
    raw_hashes: dict[Path, str] = {}
    applied = 0
    held = 0

    for item in plan.items:
        can_run = item.action in {"move", "copy"} or (
            allow_new_folders and item.action in {"move-confirm-folder", "copy-confirm-folder"}
        )
        if not can_run or not item.proposed_destination:
            held += 1
            outcomes.append(
                {
                    "source": item.source,
                    "status": "held",
                    "destination": item.proposed_destination,
                    "action": item.action,
                    "reason": item.reason,
                    "candidate_actions": list(item.candidate_actions),
                }
            )
            continue

        src_path = Path(item.source).resolve()
        dst_path = (resolved_vault / item.proposed_destination).resolve()
        if not dst_path.is_relative_to(resolved_vault):
            held += 1
            outcomes.append({"source": item.source, "status": "held", "destination": None, "reason": "Destination escapes vault_root"})
            continue
        if dst_path.exists():
            held += 1
            outcomes.append({"source": item.source, "status": "held", "destination": item.proposed_destination, "reason": "Collision at destination"})
            continue
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        if item.preserve_raw_bytes:
            raw_hashes[dst_path] = _sha256_bytes(src_path)
        if item.action.startswith("copy"):
            copy_pairs.append((src_path, dst_path))
        else:
            move_pairs.append((src_path, dst_path))
        if not item.preserve_raw_bytes and dst_path.suffix.lower() in {".md", ".markdown"}:
            md_post_fold.append(dst_path)
        applied += 1
        outcomes.append(
            {
                "source": item.source,
                "status": "copied" if item.action.startswith("copy") else "moved",
                "destination": item.proposed_destination,
                "action": item.action,
                "reason": item.reason,
                "candidate_actions": list(item.candidate_actions),
            }
        )

    journal_path: str | None = None
    if move_pairs:
        res = execute_file_operations(
            operation="move",
            pairs=move_pairs,
            active_root=resolved_vault,
            is_vault_root=True,
            repair_links=True,
            dry_run=False,
        )
        journal_path = res.journal_path or None
    for src_p, dst_p in copy_pairs:
        shutil.copy2(src_p, dst_p)

    for dst_p, expected_hash in raw_hashes.items():
        if not dst_p.is_file() or _sha256_bytes(dst_p) != expected_hash:
            raise RuntimeError(f"Raw payload hash mismatch after triage: {dst_p}")

    for md_path in md_post_fold:
        if md_path.is_file():
            orig = md_path.read_text(encoding="utf-8-sig")
            folded = _fold_inbox_fields(orig)
            if folded != orig:
                md_path.write_text(folded, encoding="utf-8", newline="\n")

    mocs_updated: tuple[str, ...] = ()
    if applied > 0:
        layout = load_active_vault_layout(
            resolved_vault,
            preset_override=preset_override,
            user_home=user_home,
            repo_root=repo_root,
        )
        moc_rep = sync_mocs(resolved_vault, layout=layout)
        mocs_updated = tuple((*moc_rep.created_mocs, *moc_rep.updated_mocs))

    return TriageExecutionResult(
        plan=plan,
        dry_run=False,
        applied_count=applied,
        held_count=held,
        outcomes=tuple(outcomes),
        mocs_updated=mocs_updated,
        journal_path=journal_path,
    )
