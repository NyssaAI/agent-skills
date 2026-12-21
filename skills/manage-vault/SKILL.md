---
name: manage-vault
description: >-
  **ORCHESTRATOR SKILL** - Manage Vault Scope (`vault_root`, the user's primary user-files directory) using spanning-tree folder schemas (`para`, `standard`, or `custom`), universal MOCs, archiving, Ubiquitous Language glossaries, reconciliation, and link-safe kebab-case validation.
  USE FOR: "reconcile vault documents", "archive this project", "reactivate archived project", "create or prune MOC", "check vault navigation", "import calendar/email records into vault", "validate vault schema", "fix vault folder casing".
  INVOKES: references/workflow-*.md, scripts/validate_vault.py.
  DO NOT USE FOR: inbox or drop-folder file triage (`file-triage`), live day planning (`daily-tasks`), standalone non-vault moves (`manage-file-operations`), or personal voice drafting (`write-like-me`).
---

# Manage Vault

> [!IMPORTANT] Scope Directive
> Independent schema-driven vault manager operating on `Vault Scope` (`vault_root`, the user's primary directory for personal or shared user files, notes, and work records). Owns universal MOCs (`moc` defaults to `true`), archiving, Ubiquitous Language glossaries, reconciliation, and spanning-tree schema validation across `para`, `standard`, and `custom` layouts. Does NOT own inbox or drop-folder triage (`file-triage`), day planning (`daily-tasks`), standalone file moves (`manage-file-operations`), or voice drafting (`write-like-me`).

## Routing & Workflows

- **Create / curate / prune MOCs**: [mocs](references/workflow-mocs.md) & [navigation](references/guide-navigation.md) (`scripts/validate_vault.py sync-mocs`)
- **Reconcile / revise**: [reconcile](references/workflow-reconcile.md) & [revisions](references/rule-revisions.md)
- **Archive / reactivate**: [archive](references/workflow-archive.md) & [lifecycle](references/guide-lifecycle.md) (`scripts/validate_vault.py archive` / `reactivate`)
- **Audit / repair links**: [navigate](references/workflow-navigate.md)
- **Import records**: [import-records](references/workflow-import-records.md) & [sources](references/rule-source-records.md)
- **Validate / init / fix casing**: [validate_vault.py](scripts/validate_vault.py) (`validate` / `init` / `fix-case`; `file-inbox` delegates to `file-triage`)
- **Inbox or drop-folder classification**: Delegate to peer skill `file-triage`.

## Supporting Guides & Schema Assets

- **Guides**: [vault conventions](references/guide-vault-conventions.md), [folder conventions](references/guide-folder-conventions.md), [frontmatter schemas](references/guide-frontmatter-schemas.md), [Ubiquitous Language glossary](references/guide-glossary.md).
- **Spanning-Tree Schema & Presets**: [vault-schema.schema.json](assets/vault-schema.schema.json), [preset-para.json](assets/preset-para.json), [preset-standard.json](assets/preset-standard.json).

## Invariants

1. **Universal `vault_root` conventions**: Lowercase `kebab-case` folder naming (`VAULT-FOLDER-CASE` warns and offers link-safe `fix-case --apply`), `YYYY.MM.DD-<slug>` preference for time-bound topic folders (such as projects), universal MOCs (`moc` omitted defaults to `true` on static/topic nodes without `indexFile`), universal archiving (`roles.archives`), universal Ubiquitous Language glossary (`roles.glossary`), and zero `.nyssa-ai/` files inside `vault_root` (only `.temp/`).
2. **4-Layer Vault Resolution**: Explicit CLI/tool parameter -> Project `./.nyssa-ai/vaults.json` -> Global `~/.nyssa-ai/shared/vaults.json` (registered in `config-manifest.json`, with legacy `paraVault.vaultRoot` fallback) -> shipped presets (`para` or `standard`).
3. **Frontmatter & Payloads**: Keep `.eml`/`.ics`/transcripts unchanged; work records (`RecordKind`) use `state` (never `task-state`); prose notes use `document-maturity`/`canonical`.

## Verification

- [ ] Frontmatter roles, links, MOCs, and Ubiquitous Language glossary valid; zero `.nyssa-ai/` inside `vault_root`.
- [ ] Payloads unchanged; `state` and archive fields accurate; `scripts/validate_vault.py validate <vault_root>` passes.
