---
id: C-05
kind: domain-model
status: active
---

# C-05: PARA Vault Lifecycle Aligned to Structured Work Records

## Summary

Organizes a Markdown knowledge vault (`vault_root`) across `0-inbox/`, `1-projects/`, `2-areas/`, `3-resources/`, and `4-archives/` by operational use while coexisting cleanly with `daily-tasks` structured work records. Deterministic CLIs automate `0-inbox/` placement, canonical `4-archives/` lifecycle transitions, L0/L1 `Map of Content (MOC)` indexing, lowercase `kebab-case` folder and Ubiquitous Language glossary validation, and frontmatter and link auditing.

## Core Model / Stages

- **Deterministic `0-inbox/` Filing**: Evaluates `Inbox Capture` items in strict order (`1-projects/` -> `2-areas/` -> `3-resources/` -> `4-archives/`), folds inbox-only `filing-hint` and `context` fields into note body history before removal, places one canonical working copy without `0-inbox/archive/` duplicates, and leaves ambiguous items safely in `0-inbox/`.
- **Canonical `4-archives/` Placement & Reactivation**: Moves finished, cancelled, abandoned, or superseded `Project` trees intact to `4-archives/<project-folder>/` (stamping `archived`, `archived-from`, and `archive-reason` on `project-index.md` only and halting on folder collisions), places individual archived notes flat in `4-archives/<note>.md`, pairs archived native `Source Record` files in `4-archives/` with `<stem>-<ext>-archive-metadata.md`, and preserves dated archive provenance in body text upon reactivation.
- **Automatic L0/L1 `Map of Content (MOC)` Indexing**: Generates, refreshes, splits (L0 `00-<area>-index.md` to L1 `01-<subtopic>-index.md` at 15+ related notes without L2 nesting or L0/L1 duplication), and prunes Area and Resource Maps of Content while linking active `1-projects/` `project-index.md` records and leaving underlying notes untouched.
- **Work-Record Preservation, `Source Record` Immutability & Vault Audits**: Preserves `daily-tasks` `RecordKind` work records (`project`, `milestone`, `task`, `blocker`, `daily-plan`) governed by `state` and `## Definition of Done`, keeps imported `.eml`, `.ics`, and transcript payloads byte-identical in `2-areas/`, and validates directories, SKOS glossaries, frontmatter roles, and internal links.

## Invariants & Rules

- Classification never relies on note age, file format, `Document Maturity`, or `canonical` authority, and `4-archives/` never creates category or year subfolders (`4-archives/projects/` or `0-inbox/archive/` are prohibited).
- Area MOCs, `2-areas/daily-plans/`, active Area notes, and `3-resources/` collections are never auto-archived without explicit user instruction, and `1-projects/` uses `project-index.md` rather than Area-style `00-*-index.md` MOCs.
- Vault reconciliation and MOC indexing never rewrite valid `daily-tasks` work records into prose notes, never mutate `## Definition of Done` item UUIDs, and never write retired `task-state`.
- Canonical reference documents (`canonical: true`) require explicit user approval before substantive edits.

## Participating Features

- [F-03.01: Classify Inbox Capture Items into Canonical PARA Categories](../features/f-03.01/feature.md): Defines operational `PARA Category` decision order and ambiguity rules for `0-inbox/` captures.
- [F-03.02: Automate Deterministic Inbox Filing into Resolved PARA Destinations](../features/f-03.02/feature.md): Executes deterministic `0-inbox/` placement, intent-field body preservation, and single-copy routing via CLI and workflow.
- [F-03.03: Archive Vault Projects and Notes into Canonical Archive Locations](../features/f-03.03/feature.md): Enforces intact `4-archives/<project-folder>/` placement, flat note and `Source Record` companion archiving, and provenance-preserving reactivation.
- [F-03.04: Import Source Record Snapshots with Immutable Native Payloads](../features/f-03.04/feature.md): Files `.eml`, `.ics`, and meeting transcripts into `2-areas/` without mutating native payloads or headers.
- [F-04.01: Reconcile Vault Notes While Preserving Structured Work Records](../features/f-04.01/feature.md): Revises prose notes while keeping `daily-tasks` `RecordKind` files and `## Definition of Done` checklists intact.
- [F-04.02: Generate and Synchronize Area Maps of Content Automatically](../features/f-04.02/feature.md): Creates, curates, splits (L0 to L1), and prunes `00-<area>-index.md` and `01-<subtopic>-index.md` Maps of Content deterministically.
- [F-04.03: Validate Mandatory PARA Directories and SKOS Glossary Structure](../features/f-04.03/feature.md): Scaffolds and validates lowercase `kebab-case` PARA folders, `people/` and `organization/` links, and Ubiquitous Language glossary rules.
- [F-04.04: Audit Vault Frontmatter Fields and Broken Internal Links](../features/f-04.04/feature.md): Validates `RecordKind` `state` versus `Document Maturity` frontmatter fields, retired `task-state` migrations, and internal link targets.
