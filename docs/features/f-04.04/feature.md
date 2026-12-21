---
id: F-04.04
group: "04"
status: completed
---

# F-04.04 Audit Vault Frontmatter Fields and Broken Internal Links

## Summary

Inspect vault Markdown frontmatter for `RecordKind` `state` versus `Document Maturity` compliance, flag retired `task-state` keys with dry-run migration diffs, and report broken internal links or orphan notes.

## User Need

As a PARA vault grows to hundreds of notes and `daily-tasks` records, users and agents need `validate_vault.py` to catch frontmatter drift, retired `task-state` keys, dead relative links or wikilinks, and orphaned unindexed notes deterministically instead of relying on manual LLM file scans.

## Conceptual Context

- [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md): Validates `RecordKind` `state` versus `Document Maturity` frontmatter fields, retired `task-state` migrations, and internal link targets.

## Use Cases

None yet.

## Scope

- Extend `src/manage_vault/` and `validate_vault.py` with deterministic frontmatter parsing for every `.md` document outside `.temp/` and external dot-folders.
- Verify that `RecordKind` work records (`project`, `milestone`, `task`, `blocker`, `daily-plan`) carry valid `state` values (`not-started`, `in-progress`, `completed`, `cancelled`, or `open` / `resolved` for blockers) and embedded `## Definition of Done` sections where required, while prose notes in `2-areas/` and `3-resources/` use valid `document-maturity` values (`raw`, `draft`, `reviewed`, `established`).
- Flag retired frontmatter keys (`task-state`, `project-state`, `milestone-state`, `blocker-state`, `template-maturity`, `developing`, `refining`) and generate non-destructive dry-run migration previews (`--migrate-dry-run`).
- Audit relative Markdown links (`[label](path#heading)`) and `[[wikilinks]]` across `vault_root` (ignoring fenced code blocks) to report broken file targets, missing heading anchors, and unlinked orphan notes outside `0-inbox/`.

## Out of Scope

- Automatically mutating `canonical: true` note bodies or executing destructive deletes without user approval.

## Inputs

- Target `vault_root` path and optional `--check-links`, `--check-frontmatter`, or `--migrate-dry-run` flags on `validate_vault.py`.

## Outputs

- Structured `VaultFinding` entries pinpointing invalid frontmatter fields, retired keys with proposed unified diffs, broken link sources/targets, and orphan note paths.

## Acceptance

- Notes containing retired `task-state` or invalid `document-maturity` values fail validation with exact line/field diagnostics and a valid `--migrate-dry-run` preview without modifying files on disk.
- Valid `daily-tasks` `RecordKind` files without `document-maturity` pass with zero false-positive warnings.
- Broken relative links and broken `[[wikilinks]]` outside fenced code blocks are reported with source path, line number, and missing target, while links inside fenced code examples are ignored.

## Dependencies

- `F-04.01`
- `F-04.03`
