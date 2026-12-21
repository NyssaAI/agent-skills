---
id: F-03.01
group: "03"
status: completed
---

# F-03.01 Classify Inbox Capture Items into Canonical PARA Categories

## Summary

Route unprocessed `0-inbox/` captures by operational use into `1-projects/`, `2-areas/`, `3-resources/`, or `4-archives/` while keeping one working copy and leaving ambiguous items in `0-inbox/`.

## User Need

Knowledge workers capturing quick notes, clippings, and attachments into `0-inbox/` need reliable operational placement into one active `PARA Category` without duplicate inbox archive copies or guessed destinations.

## Conceptual Context

- [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md): Defines operational `PARA Category` decision order and ambiguity rules for `0-inbox/` captures.

## Use Cases

None yet.

## Scope

- Evaluate `Inbox Capture` items (`0-inbox/`) in strict operational order: `1-projects/` (finite outcome-bound effort), `2-areas/` (ongoing responsibility), `3-resources/` (reusable reference topic or template), and `4-archives/` (inactive retained record).
- Honor explicit `filing-hint`, `context`, and `source` frontmatter clues and existing local subfolder schemes before proposing new subdirectories.
- Retain a single canonical working copy at the resolved destination without creating a `0-inbox/archive/` shadow duplicate.
- Leave items lacking clear operational context inside `0-inbox/` and prompt the user rather than guessing by age, format, `Document Maturity`, or `canonical` flags.

## Out of Scope

- Hand-authoring unaccepted `daily-tasks` `Task` or `Project` records from raw brainstorms without explicit user task acceptance.

## Inputs

- Unprocessed `0-inbox/` items, existing `vault_root` folder hierarchy, and optional user filing hints.

## Outputs

- Placed files inside their resolved `PARA Category` folders and a list of any unresolved items kept in `0-inbox/`.

## Acceptance

- Classified `0-inbox/` captures exist as a single working copy at their target `PARA Category` path with zero `0-inbox/archive/` duplicates created.
- Ambiguous captures lacking sufficient context remain untouched in `0-inbox/` with concrete clarifying questions.
- Zero items are classified solely by file extension, creation date, or `Document Maturity`.

## Dependencies

- `F-00.01`
- `F-02.01`
