---
id: F-03.02
group: "03"
status: completed
---

# F-03.02 Automate Deterministic Inbox Filing into Resolved PARA Destinations

## Summary

Execute `0-inbox/` filing deterministically inside `manage-vault`, folding `filing-hint` and `context` fields into note bodies before stripping inbox-only frontmatter, avoiding `0-inbox/archive/` shadow duplicates, and holding unresolved items in `0-inbox/`.

## User Need

Vault owners dropping quick notes and captures into `0-inbox/` need a deterministic `file-inbox` runner inside `manage-vault` that executes frontmatter cleanup, destination routing, collision safety, and link updates without manual multi-step shell edits.

## Conceptual Context

- [C-04: Non-Destructive File Operations & Reference-Safe Link Repair](../../concepts/c-04-non-destructive-file-operations-and-link-repair.md): Composes hash-verified moves, collision suffixes, and link repair when moving resolved `0-inbox/` captures into PARA folders.
- [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md): Executes deterministic `0-inbox/` placement, intent-field body preservation, and single-copy routing via CLI and workflow.

## Use Cases

None yet.

## Scope

- Extend `src/manage_vault/` and `manage-vault`'s bundled CLI with `file-inbox` (`plan` and `execute` modes) for `0-inbox/` items.
- Inspect `filing-hint`, `context`, `source`, `type`, `document-maturity`, `state`, and `canonical` metadata on each `Inbox Capture` and resolve target paths across `1-projects/`, `2-areas/`, `3-resources/`, and `4-archives/` (supporting new `1-projects/YYYY.MM.DD-<slug>/project-index.md` creation when requested).
- Preserve substantive `filing-hint` and `context` notes inside the working Markdown body before removing inbox-only frontmatter fields, without promoting `Document Maturity` or `canonical` authority automatically.
- Keep unresolved or ambiguous captures untouched in `0-inbox/` with structured follow-up prompts, surface candidate action items without authoring unapproved `Task` records, forbid `0-inbox/archive/` creation, and execute moves through `src/file_operations/` SHA-256 verification and link repair.

## Out of Scope

- Live daily planning or task state mutations (owned by `daily-tasks`).
- Lifecycle archiving of active projects or notes already filed outside `0-inbox/` (covered by `F-03.03`).

## Inputs

- Target `vault_root`, optional explicit item-to-destination overrides or `--filing-plan` JSON, and optional `--dry-run` flag.

## Outputs

- Single canonical working copies placed at resolved `PARA Category` paths, updated parent indexes and relative links, untouched unresolved items in `0-inbox/` with clarification prompts, and a structured JSON filing receipt.

## Acceptance

- Resolved `0-inbox/` captures move to their target `PARA Category` path with `filing-hint` and `context` preserved in body prose, removed from frontmatter, and zero `0-inbox/archive/` shadow duplicates created.
- Captures lacking an unambiguous operational destination remain untouched in `0-inbox/` rather than being guessed or dumped into `4-archives/`.
- Candidate action items discovered in filed notes are returned in the report summary with zero unapproved `Task` files created under `1-projects/`.

## Dependencies

- `F-02.02`
- `F-02.03`
- `F-03.01`
