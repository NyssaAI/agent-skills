# Shared Vault Conventions

> [!IMPORTANT] Scope Directive
> Defines governing locations, zero-`.nyssa-ai/` boundaries, and `vault_root/.temp/` scratch rules for a recognized `vault_root`. Does NOT own classification (`rule-classification.md`) or frontmatter schemas (`guide-frontmatter-schemas.md`).

Apply only inside a recognized `vault_root`. Read the file-management foundation (`skills/manage-file-operations/references/foundation-file-management.md`) first if not already in context.

## Locations and governing rules

- **Default roots**: `0-inbox/`, `1-projects/`, `2-areas/` (mandatory: `calendar/`, `daily-plans/`, `decisions/`, `email/`, `meetings/`), `3-resources/` (mandatory: `glossary/`, `goals/`, `organization/`, `people/`, `rules/`, `templates/`), and `4-archives/`. Never create `0-inbox/archive/`, invent top-level folders when unknown, or reorganize unrelated files. Enforce layout via [validate_vault.py](../scripts/validate_vault.py).
- **Rules precedence**: Supplied override -> existing index links -> `3-resources/rules/` -> these defaults. Resolve competing canonical rules via [authority rule](guide-frontmatter-schemas.md#authority-and-tags).
- **Frontmatter roles**: Prose notes/MOCs use `document-maturity`; work records (`project`, `milestone`, `task`, `blocker`, `daily-plan`) use `state` (never write `task-state`). Follow [legacy compatibility](guide-frontmatter-schemas.md#legacy-metadata-compatibility) before migrating metadata.

## Temporary work

Use `vault_root/.temp/` per `skills/manage-file-operations/references/rule-safe-operations.md#intermediate-work`. Scratch needs no frontmatter or index entry. Never place scripts, exports, `artifacts/`, or backups at `vault_root` root. Verify any promoted deliverable before cleanup.

## Dot-folders and ignore rules

- **Zero `.nyssa-ai/` in `vault_root`**: Configuration lives in `user_home`/`repo_root` and runtime state in `runtime_root`. Only `vault_root/.temp/` is permitted.
- **External dot-folders** (`.obsidian/`, `.git/`): Exclude from scans, indexing, and cleanup; never move vault content into them.
- **Ignore files**: Preserve `.gitignore` and `.stignore`; apply `.temp/` exclusion without altering unrelated rules.

See [folder conventions](guide-folder-conventions.md) for paths and [classification](rule-classification.md) for ownership.
