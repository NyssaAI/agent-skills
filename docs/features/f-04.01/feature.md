---
id: F-04.01
group: "04"
status: completed
---

# F-04.01 Reconcile Vault Notes While Preserving Structured Work Records

## Summary

Update prose knowledge notes using `Document Maturity` while preserving `daily-tasks` `RecordKind` work records (`Project`, `Milestone`, `Task`, `External Blocker`, `Daily Plan`) and `## Definition of Done` checklists intact.

## User Need

Users running both `manage-vault` and `daily-tasks` against the same `vault_root` need note reconciliation and revision workflows that never flatten structured work records, strip `## Definition of Done` item IDs, or write retired `task-state` fields.

## Conceptual Context

- [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md): Revises prose notes while keeping `daily-tasks` `RecordKind` files and `## Definition of Done` checklists intact.

## Use Cases

None yet.

## Scope

- Reconcile prose knowledge notes, rules, templates, and Maps of Content across `2-areas/` and `3-resources/` using `Document Maturity` (`raw`, `draft`, `reviewed`, `established`) and `canonical` edit guards.
- Recognize `daily-tasks` `RecordKind` records (`project`, `milestone`, `task`, `blocker`, `daily-plan`) governed by `state` (`ProjectState`, `MilestoneState`, `TaskState`, `BlockerState`) and preserve their folder topology and `## Definition of Done` checklists (`<!-- id: UUID -->`) in place.
- Require explicit user approval before modifying `canonical: true` reference notes and preserve protected revision snapshots before substantive rewrites of `established` notes.

## Out of Scope

- Live daily task planning, rollover scheduling, or check-in ceremonies (owned by `daily-tasks`).

## Inputs

- Target `vault_root` notes or directories selected for reconciliation or revision.

## Outputs

- Updated prose notes with intact work-record frontmatter, preserved `## Definition of Done` checklists, and valid links.

## Acceptance

- Reconciling a folder containing both prose notes and `daily-tasks` `Task` or `Milestone` files leaves every `RecordKind` file's `state` and `## Definition of Done` item UUIDs unchanged and never injects `task-state` or mandatory `document-maturity` onto work records.
- Substantive edits to `canonical: true` documents are proposed for confirmation rather than applied silently.

## Dependencies

- `F-00.01`
- `F-02.01`
