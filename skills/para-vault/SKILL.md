---
name: para-vault
description: >-
  **ORCHESTRATOR SKILL** — Manage PARA vaults (`0-inbox/` to `4-archives/`).
  USE FOR: "place files from 0-inbox", "file this note into PARA", "process vault inbox", "reconcile vault documents", "archive this project", "create or prune MOC", "check vault navigation", "import calendar/email records into vault".
  INVOKES: references/workflow-*.md, scripts/validate_vault.py.
  DO NOT USE FOR: live day planning, non-PARA moves (`manage-file-operations`), or drafting (`write-like-me`).
---

# PARA Vault

> [!IMPORTANT] Scope Directive
> Independent PARA vault manager. Does NOT own day planning, standalone moves (`manage-file-operations`), or drafting (`write-like-me`).

## Triage

- **Place `0-inbox/` / file notes**: [file](references/workflow-file.md) & [classify](references/rule-classification.md) (`scripts/validate_vault.py file-inbox`)
- **Create / curate / prune MOCs**: [mocs](references/workflow-mocs.md) & [navigation](references/guide-navigation.md) (`scripts/validate_vault.py sync-mocs`)
- **Reconcile / revise**: [reconcile](references/workflow-reconcile.md) & [revisions](references/rule-revisions.md)
- **Archive / reactivate**: [archive](references/workflow-archive.md) & [lifecycle](references/guide-lifecycle.md) (`scripts/validate_vault.py archive` / `reactivate`)
- **Audit / repair links**: [navigate](references/workflow-navigate.md)
- **Import records**: [import-records](references/workflow-import-records.md) & [sources](references/rule-source-records.md)
- **Validate / init layout**: [validate_vault.py](scripts/validate_vault.py) (`validate` / `init`)

## Invariants

1. `0-inbox/` -> `1-projects/` -> `2-areas/` -> `3-resources/` -> `4-archives/` (no `0-inbox/archive/`, [conventions](references/guide-vault-conventions.md)); lowercase `kebab-case` dirs & `.md` files (excluding `.temp/`, external dot-folders, app/attachment files).
2. Mandatory subdirs ([folders](references/guide-folder-conventions.md)): `2-areas/` (`calendar/`, `daily-plans/`, `decisions/`, `email/`, `meetings/`) and `3-resources/` (`glossary/` per [glossary](references/guide-glossary.md), `goals/`, `organization/`, `people/`, `rules/`, `templates/`).
3. Roles ([schemas](references/guide-frontmatter-schemas.md)): `type`, `document-maturity`/`canonical` (notes), `state` (work records; no `task-state`); zero `.nyssa-ai/` in `vault_root` (only `.temp/`).
4. Keep `.eml`/`.ics`/transcripts unchanged; propose canonical edits; compose with `manage-file-operations`.

## Verification

- [ ] `0-inbox/` placed; unresolved stay in `0-inbox/`.
- [ ] Frontmatter roles, links, MOCs valid; zero `.nyssa-ai/`.
- [ ] Payloads unchanged; `state` and archive fields accurate; `scripts/validate_vault.py validate <vault_root>` passes.
