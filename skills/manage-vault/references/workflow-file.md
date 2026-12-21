# Workflow: File PARA Content

> [!IMPORTANT] Scope Directive
> This workflow handles classifying and filing `Inbox Capture` items and notes into `vault_root`, processing `0-inbox/`, and creating `Project` folders and `project-index.md` records. It does NOT own general file safety operations (owned by `manage-file-operations`), candidate task extraction/acceptance or daily planning, document reconciliation (owned by `workflow-reconcile.md`), or archiving/reactivation lifecycles (owned by `workflow-archive.md`).

Choose a working home or file content in a recognized `vault_root`. This workflow also creates a requested `Project` folder and its `project-index.md`. For a placement-only request, give the `PARA Category` decision and rationale without changing files.

## Establish the destination

Read [vault conventions](guide-vault-conventions.md) to resolve accepted locations within `vault_root` and governing rules. Never create `.nyssa-ai/` inside `vault_root`. Use [classification](rule-classification.md) when ownership is undecided and [folder conventions](guide-folder-conventions.md) for the actual layout (including `1-projects/` structured work records and `2-areas/daily-plans/YYYY.MM.DD-daily-plan.md` for `Daily Plan` records). Preserve the user's explicit destination and existing local scheme.

## File the content

New content with a known destination can be filed directly. Content already captured in `0-inbox/` (`Inbox Capture`) follows the inbox workflow below, even when its destination is known. This includes `Source Record` payloads held while required filing information was unresolved; process them once that information is resolved.

For newly authored content with a known home, create it there using the applicable [frontmatter schema](guide-frontmatter-schemas.md) (`document-maturity` for knowledge/resource notes; `state` for `RecordKind` work records, never writing retired `task-state`), naming guidance (`skills/manage-file-operations/references/rule-safe-operations.md#naming-and-dates`), and [index ownership rules](guide-navigation.md#index-ownership-and-links). There is no captured original to preserve or inbox stage to create. For an existing `Inbox Capture`:

1. Inspect `filing-hint`, `context`, `source`, `document-maturity` or `state`, `canonical` authority, and any tags. Apply [protected-revision rules](rule-revisions.md#protected-revisions) before substantive editing.
2. Resolve the destination from the user or accepted folder conventions. Use [PARA classification](rule-classification.md#evaluation-order) when choosing among the four `PARA Category` homes; apply [vault folder conventions](guide-folder-conventions.md) for the actual layout and `Source Record` destinations. Leave an `Inbox Capture` in `0-inbox/` if its destination or usefulness remains unresolved; uncertainty is not grounds for archiving.
3. Keep one working copy at its resolved home. An unchanged capture can move directly; do not create a `0-inbox/archive/` subfolder or a permanent safety duplicate merely because it passed through the inbox. Routine routing and metadata cleanup that preserves all substantive content needs only a rollback copy in `vault_root/.temp/` until verification. Before substantive rewriting, preserve restorable history; if durable version history is unavailable, retain an unchanged snapshot in the accepted archive location using the [protected-revision preservation rule](rule-revisions.md#protected-revisions). Existing historical copies remain unchanged; this rule does not authorize their migration or deletion.
4. On the working note, correct metadata and apply the [inbox intent-field rule](guide-frontmatter-schemas.md#inbox-only-intent-fields), preserving substantive context in the body before removing those fields. Filing alone promotes neither `document-maturity` nor `canonical` authority. Preserve native formats unchanged.
5. Preserve the existing capture name unless the task includes renaming or an accepted `Source Record` date convention requires it. Apply naming and date rules to required new names; move the working note without overwriting another item. Follow the [move checklist](guide-navigation.md#move-checklist) to update source and destination indexes and working-folder registers, repair affected references, and verify the result before removing the working source.
6. Add `## Related` only when clear, valuable links exist.

If a note is not useful, delete only with explicit user authorization; otherwise archive it with a reason, subject to the [archive exclusions](guide-lifecycle.md#archive-workflow).

## Compose only the work needed

- For deterministic batch `0-inbox/` routing (`filing-hint` / `context` folded to body, ambiguous items held in `0-inbox/`, hash-verified moves with zero `0-inbox/archive/`), run `python "<skill-dir>/scripts/validate_vault.py" file-inbox <vault_root> --json` (or `--dry-run --json` first).
- For moves, copies, collisions, and recovery, use manage-file-operations (`skills/manage-file-operations/SKILL.md`); apply the vault navigation checklist linked above before source cleanup.
- For supplied email/calendar `Source Record` identity, version precedence, or unresolved filing dates, use [import-records](workflow-import-records.md). It owns source interpretation; use this workflow only for its inbox filing steps.
- For `Project` creation, use the [`Project` index schema](guide-frontmatter-schemas.md#project-index) (`1-projects/YYYY.MM.DD-<slug>/project-index.md` with `type: project` and `state: not-started`) and [project identity convention](guide-folder-conventions.md#project-identities); create only the milestone (`mN-<slug>/`), blocker (`blockers/`), or working folders the task needs and connect `project-index.md` to its owning Area MOC. An unagreed `target_date` / `deadline` stays absent.
- When filed inbox notes surface candidate action items that the user wants tracked as tasks, milestones, or daily plans, do not hand-author unaccepted task records during general note filing; surface candidate action items to the user instead.
- When the requested result is archiving/reactivation, use [archive](workflow-archive.md); when it is reconciling or revising accepted content, use [reconcile](workflow-reconcile.md).

Report final homes, any retained history or `Source Record` evidence and why it was needed, navigation changes, and unresolved captures or placement decisions. Filing alone does not promote maturity or canonical authority.

---

## Verification

Before reporting completion of any PARA filing or `Project` creation task:
- [ ] Confirm each filed item has a single active home in the resolved `PARA Category` (`1-projects/`, `2-areas/`, `3-resources/`, `4-archives/`) with no `0-inbox/archive/` shadow duplicate and zero `.nyssa-ai/` directories inside `vault_root`.
- [ ] Confirm frontmatter conforms to [`../references/guide-frontmatter-schemas.md`](guide-frontmatter-schemas.md) (`document-maturity` on prose notes; `type: project` and `state` on `project-index.md`, never writing retired `task-state`), and inbox-only intent fields (`filing-hint`, `context`) were preserved in body text before removal.
- [ ] Confirm unaccepted candidate action items were surfaced to the user rather than hand-authored as structured task records during general note filing.
- [ ] Confirm source and destination indexes, MOCs, and relative links resolve cleanly before removing any `0-inbox/` capture source, and run [validate_vault.py](../scripts/validate_vault.py) when initializing or auditing vault layout.
