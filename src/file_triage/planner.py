"""Responsibility: Build deterministic dry-run triage plans, single-file explanations, and GFM Markdown tables.
Public interface:
+-- TriageBatchPlan
+-- TriageItemPlan
+-- explain_file(file_path, vault_root, preset_override, user_home, repo_root)
+-- plan_triage(source_dir, vault_root, copy_mode, preset_override, user_home, repo_root)
`-- render_plan_markdown(plan)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from file_triage.scorer import (
    FileSignals,
    TriageCandidate,
    extract_file_signals,
    load_active_vault_layout,
    score_candidates,
)
from manage_vault.vault_schema import VaultLayout, resolve_role_path

_MIN_CONFIDENT_SCORE = 40


@dataclass(frozen=True)
class TriageItemPlan:
    """Planned routing decision for one source file."""

    source: str
    detected_kind: str
    signals: tuple[str, ...]
    proposed_destination: str | None
    proposed_filename: str
    confidence: str
    action: str
    preserve_raw_bytes: bool
    needs_new_folder: bool
    candidate_actions: tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class TriageBatchPlan:
    """Complete dry-run triage plan for a source directory."""

    source_dir: str
    vault_root: str
    preset: str
    operation_mode: str
    on_ambiguous: str
    auto_create_topic_folders: str
    items: tuple[TriageItemPlan, ...]


def _kebab_filename(file_path: Path, signals: FileSignals) -> str:
    stem = file_path.stem.strip()
    ext = file_path.suffix.lower()
    if signals.preserve_raw_bytes and re.fullmatch(r"[a-z0-9._-]+", file_path.name):
        return file_path.name
    kebab = re.sub(r"[^a-zA-Z0-9.]+", "-", stem.lower()).strip("-") or "untitled"
    return f"{kebab}{ext}"


def _build_item_plan(
    file_path: Path,
    vault_root: Path,
    layout: VaultLayout,
    *,
    copy_mode: bool,
) -> TriageItemPlan:
    signals = extract_file_signals(file_path, vault_root)
    candidates = score_candidates(signals, layout, vault_root)
    proposed_name = _kebab_filename(file_path, signals)
    detected_kind = (
        f"RecordKind:{signals.record_kind}"
        if signals.record_kind
        else ("SourceRecord" if signals.preserve_raw_bytes else "MarkdownNote")
    )
    resolved_src = file_path.resolve()
    resolved_vault = vault_root.resolve()
    in_vault = resolved_src.is_relative_to(resolved_vault)
    verb = "copy" if (copy_mode and not in_vault) else "move"

    if not candidates or candidates[0].score < _MIN_CONFIDENT_SCORE:
        policy = layout.triage_policy.on_ambiguous
        action = "hold-in-inbox" if policy == "hold-in-inbox" else "ask-user"
        return TriageItemPlan(
            source=str(file_path),
            detected_kind=detected_kind,
            signals=signals.keywords[:4],
            proposed_destination=None,
            proposed_filename=proposed_name,
            confidence="low",
            action=action,
            preserve_raw_bytes=signals.preserve_raw_bytes,
            needs_new_folder=False,
            candidate_actions=signals.candidate_actions,
            reason=f"Ambiguous destination; policy={policy}",
        )

    best: TriageCandidate = candidates[0]
    target_dir = (resolved_vault / best.relative_dir).resolve()
    needs_new = not target_dir.is_dir()
    if needs_new and layout.triage_policy.auto_create_topic_folders == "deny":
        return TriageItemPlan(
            source=str(file_path),
            detected_kind=detected_kind,
            signals=best.reasons,
            proposed_destination=best.relative_dir,
            proposed_filename=proposed_name,
            confidence="medium",
            action="hold-new-folder-denied",
            preserve_raw_bytes=best.preserve_raw_bytes,
            needs_new_folder=True,
            candidate_actions=signals.candidate_actions,
            reason="autoCreateTopicFolders=deny",
        )

    conf = "high" if best.score >= 70 else "medium"
    dest_file = (target_dir / proposed_name).resolve()
    if dest_file.exists():
        action = "collision-hold"
        reason = f"Collision at {best.relative_dir}/{proposed_name}"
    elif needs_new and layout.triage_policy.auto_create_topic_folders == "confirm":
        action = f"{verb}-confirm-folder"
        reason = f"Creates {best.relative_dir}/ ({', '.join(best.reasons)})"
    else:
        action = verb
        reason = ", ".join(best.reasons)

    return TriageItemPlan(
        source=str(file_path),
        detected_kind=detected_kind,
        signals=best.reasons,
        proposed_destination=f"{best.relative_dir}/{proposed_name}",
        proposed_filename=proposed_name,
        confidence=conf,
        action=action,
        preserve_raw_bytes=best.preserve_raw_bytes,
        needs_new_folder=needs_new,
        candidate_actions=signals.candidate_actions,
        reason=reason,
    )


def explain_file(
    file_path: Path,
    vault_root: Path,
    *,
    copy_mode: bool = False,
    preset_override: str | None = None,
    user_home: Path | None = None,
    repo_root: Path | None = None,
) -> dict[str, object]:
    """Explain classification signals and candidate destination scores for one file."""
    layout = load_active_vault_layout(
        vault_root,
        preset_override=preset_override,
        user_home=user_home,
        repo_root=repo_root,
    )
    signals = extract_file_signals(file_path, vault_root)
    candidates = score_candidates(signals, layout, vault_root)
    item = _build_item_plan(file_path, vault_root, layout, copy_mode=copy_mode)
    return {
        "source": str(file_path),
        "vault_root": str(vault_root.resolve()),
        "preset": layout.preset,
        "filing_hint": signals.filing_hint,
        "true_date": signals.true_date,
        "preserve_raw_bytes": signals.preserve_raw_bytes,
        "decision": {
            "action": item.action,
            "destination": item.proposed_destination,
            "confidence": item.confidence,
            "reason": item.reason,
        },
        "candidates": [
            {"node_id": c.node_id, "relative_dir": c.relative_dir, "score": c.score, "reasons": list(c.reasons)}
            for c in candidates[:5]
        ],
    }


def plan_triage(
    source_dir: Path | None,
    vault_root: Path,
    *,
    copy_mode: bool = False,
    preset_override: str | None = None,
    user_home: Path | None = None,
    repo_root: Path | None = None,
) -> TriageBatchPlan:
    """Build a deterministic dry-run triage plan for inbox or external drop-folder files."""
    resolved_vault = vault_root.resolve()
    layout = load_active_vault_layout(
        resolved_vault,
        preset_override=preset_override,
        user_home=user_home,
        repo_root=repo_root,
    )
    if source_dir is None:
        inbox_rel = resolve_role_path(layout, "inbox") or "0-inbox"
        effective_source = (resolved_vault / inbox_rel).resolve()
    else:
        effective_source = source_dir.resolve()

    ignored = set(layout.conventions.ignored_dot_dirs) | {".nyssa-ai", "__pycache__"}
    files: list[Path] = []
    if effective_source.is_file():
        files = [effective_source]
    elif effective_source.is_dir():
        for cand in sorted(effective_source.iterdir()):
            if cand.name.startswith(".") or cand.name in ignored:
                continue
            if cand.is_file():
                files.append(cand)

    items = tuple(_build_item_plan(f, resolved_vault, layout, copy_mode=copy_mode) for f in files)
    return TriageBatchPlan(
        source_dir=str(effective_source),
        vault_root=str(resolved_vault),
        preset=layout.preset,
        operation_mode="copy" if copy_mode else "move",
        on_ambiguous=layout.triage_policy.on_ambiguous,
        auto_create_topic_folders=layout.triage_policy.auto_create_topic_folders,
        items=items,
    )


def render_plan_markdown(plan: TriageBatchPlan) -> str:
    """Render a TriageBatchPlan as a GFM Markdown summary table."""
    lines = [
        f"### File Triage Plan (`preset: {plan.preset}`, `mode: {plan.operation_mode}`)",
        "",
        "| Source | Detected Kind & Signals | Proposed Destination | Confidence & Action |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for item in plan.items:
        src_name = Path(item.source).name
        sig_str = ", ".join(item.signals[:3]) if item.signals else "none"
        dest = item.proposed_destination or "(held)"
        lines.append(f"| `{src_name}` | `{item.detected_kind}` ({sig_str}) | `{dest}` | `{item.confidence}` / `{item.action}` |")
    if not plan.items:
        lines.append("| *(no files)* | - | - | - |")
    lines.append("")
    return "\n".join(lines)
