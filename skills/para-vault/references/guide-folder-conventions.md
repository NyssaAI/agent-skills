# Vault Folder Conventions

> [!IMPORTANT] Scope Directive
> Defines operational folder layout inside `vault_root` (`0-inbox/`, `1-projects/`, `2-areas/`, `3-resources/`, `4-archives/`). Does NOT own classification (`rule-classification.md`) or frontmatter schemas (`guide-frontmatter-schemas.md`).

Preserve accepted local layouts (including non-PARA vaults and existing `1-projects/<slug>/`).

## Capture and scratch locations

- **`0-inbox/`**: Stages unprocessed `Inbox Capture` items; newly authored content with a known home skips `0-inbox/`. Process via [workflow-file.md](workflow-file.md) into one working home (no `0-inbox/archive/`). Keep unresolved items in `0-inbox/`; put necessary pre-rewrite snapshots in `4-archives/`.
- **`.temp/`**: Use `vault_root/.temp/` per `skills/manage-file-operations/references/rule-safe-operations.md#intermediate-work` and [shared conventions](guide-vault-conventions.md#temporary-work). Never create `.nyssa-ai/` or unauthorized root files/folders.

## Folder layout

Use lowercase kebab-case slugs; organize by ownership and working purpose (never by `document-maturity`, `state`, `canonical`, or tags):
- **`0-inbox/`**: Staging folder where the user drops items when they do not yet know where they belong. Always inspect `0-inbox/` when organizing or triaging a vault; file resolved items to their PARA destination via [workflow-file.md](workflow-file.md) (no `0-inbox/archive/`), and leave ambiguous captures in `0-inbox/` until clarified.
- **`1-projects/`**: New projects use `1-projects/YYYY.MM.DD-<slug>/project-index.md` (preserving existing `1-projects/<slug>/` or legacy `*-index.md`). Optional children: milestones (`mN-<slug>/mN-<slug>.md`), tasks (`mN-<slug>/tN-<slug>.md` or `tN-<slug>.md`), blockers (`blockers/bN-<slug>.md`), and working folders (`inputs/`, `outputs/`, `discovery/`, `evidence/`) created only as needed.
- **`2-areas/`**: Ongoing responsibilities (`2-areas/<area>/`), canonical `2-areas/daily-plans/YYYY.MM.DD-daily-plan.md`, and optional `email/YYYY.MM.DD/`, `calendar/we-YYYY.MM.DD/`, `daily-notes/` only when accepted. Choose dates via [date/timezone rules](guide-frontmatter-schemas.md#date-meanings-and-configuration).
- **`3-resources/`**: Broad, reusable reference collections with default locations:
  - Core defaults: `company-context/`, `goals/`, `people/`, `rules/`, `technical-reference/`, `templates/`.
  - Optional domain collections (create or preserve when relevant to the vault): e.g., `healthcare/`, `recruiters/`. Other new top-level resource folders require explicit authorization; do not create a folder per micro-topic.
- **`4-archives/`**: Inactive items and completed/abandoned `Project` bundles.

## Area working folders

Keep `00-<area>-index.md` and Area-wide docs at `2-areas/<area>/`. Use purpose-specific working folders (e.g., `reporting/`) for coherent collections, not per note. Place finite efforts in `1-projects/` and link `project-index.md` from the Area MOC.

## Project working folders

Keep `project-index.md` at the project root, milestone files under `mN-<slug>/`, blockers under `blockers/`, and concrete collections (e.g., `evidence/contracts/`) as needed. Keep supporting prose beside what it explains; avoid generic `notes/` trees. Outside projects, keep attachments beside their owners per [navigation](guide-navigation.md#attachments).

## Source-record destinations

- Live email/calendar services govern current state; prefer source links + identifiers when no local snapshot is needed. Retain a native `Source Record` when requested, needed for evidence/offline use, or the only source; label as an observed snapshot.
- Route retained records to accepted `email/` or `calendar/` Areas (linking from projects) without creating those Areas ad hoc; otherwise use the accepted destination. Reuse identical retained copies.
- Apply [date/timezone rules](guide-frontmatter-schemas.md#date-meanings-and-configuration) and [record-update handling](rule-source-records.md#source-record-identity-and-updates).

## Archive destinations

Move finished/cancelled/abandoned/superseded `Project` bundles intact to `4-archives/<project-folder>/` (never flatten, ZIP, or scatter). Place individual archived notes and snapshots directly in `4-archives/` (no category/year subfolders or `0-inbox/archive/`). Follow [archive workflow](guide-lifecycle.md#archive-workflow).

## Project identities

On `1-projects/YYYY.MM.DD-<slug>/` collision, append `-2`/`-3` (`skills/manage-file-operations/references/rule-safe-operations.md#identity-and-collisions`) to the folder slug (`YYYY.MM.DD-<slug>-2/project-index.md`).
