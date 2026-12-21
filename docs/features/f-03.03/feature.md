---
id: F-03.03
group: "03"
status: completed
---

# F-03.03 Archive Vault Projects and Notes into Canonical Archive Locations

## Summary

Move finished or cancelled `Project` directories intact to `4-archives/<project-folder>/`, place archived notes and native `Source Record` companions flat in `4-archives/`, stamp provenance metadata, and support dated reactivation.

## User Need

Users archiving finished projects, obsolete notes, or historical `Source Record` files need a deterministic capability that knows exact `4-archives/` placement rules so projects are never flattened or merged, category or year archive subfolders are never invented, and provenance survives archiving and reactivation.

## Conceptual Context

- [C-04: Non-Destructive File Operations & Reference-Safe Link Repair](../../concepts/c-04-non-destructive-file-operations-and-link-repair.md): Composes intact directory moves, collision stops on `Project` folders, and link updates when moving items into or out of `4-archives/`.
- [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md): Enforces intact `4-archives/<project-folder>/` placement, flat note and `Source Record` companion archiving, and provenance-preserving reactivation.

## Use Cases

None yet.

## Scope

- Add deterministic `archive` and `reactivate` subcommands inside `src/manage_vault/` and `manage-vault`'s bundled CLI enforcing canonical `4-archives/` layout.
- Move completed, cancelled, abandoned, or superseded `Project` directories intact to `4-archives/<project-folder>/` (preserving `project-index.md`, `mN-<slug>/`, `tN-<slug>.md`, `blockers/`, working folders, attachments, and `## Definition of Done` checklists without flattening or ZIP compression; stopping on project-folder collisions instead of merging; stamping `archived`, `archived-from`, and `archive-reason` on `project-index.md` only).
- Move individual archived Markdown notes flat into `4-archives/<filename>.md` (`-2`/`-3` suffix on collision, zero category or year subfolders) with `archived`, `archived-from`, and `archive-reason` frontmatter, leaving `Document Maturity` unchanged and never writing retired `task-state`.
- Move archived native `Source Record` files (`.eml`, `.ics`, transcripts, binary snapshots) byte-unchanged into flat `4-archives/` alongside a generated companion `<archived-stem>-<ext>-archive-metadata.md` (`type: note`, `document-maturity: raw`, `canonical: false`, plus archive fields).
- Refuse automatic archiving of Area MOCs, `2-areas/daily-plans/`, active Area notes, or `3-resources/` collections unless explicitly authorized by item target, and on `reactivate` record prior `archived`, `archived-from`, and `archive-reason` in a dated body history entry before clearing frontmatter and repairing links.

## Out of Scope

- Permanent deletion of vault items (requires separate explicit user delete authorization).

## Inputs

- Target `vault_root`, item path(s) to archive or reactivate, `archive-reason` (or reactivation destination `PARA Category`), archive date, and optional `--successor` path when superseding a `canonical: true` note.

## Outputs

- Intact archived `Project` directories or flat archived notes and `Source Record` companion files inside `4-archives/` (or reactivated items at their resolved active `PARA Category`), repaired links and parent MOCs, and a JSON lifecycle receipt.

## Acceptance

- Archiving `1-projects/2026.12.01-alpha/` moves the entire directory tree intact to `4-archives/2026.12.01-alpha/`, adds `archived`, `archived-from`, and `archive-reason` to `project-index.md` only, leaves child task `state` and `## Definition of Done` UUIDs untouched, and creates zero `4-archives/projects/` or `4-archives/2026/` subfolders.
- Archiving a native `.eml` or `.ics` `Source Record` preserves its SHA-256 digest byte-for-byte in `4-archives/` and writes `<stem>-<ext>-archive-metadata.md` beside it.
- Attempting to archive an Area `00-*-index.md` MOC or `2-areas/daily-plans/` record without explicit target override is blocked pre-flight, and reactivating an archived item appends dated provenance history to its Markdown body before clearing archive frontmatter keys.

## Dependencies

- `F-02.02`
- `F-02.03`
- `F-04.01`
