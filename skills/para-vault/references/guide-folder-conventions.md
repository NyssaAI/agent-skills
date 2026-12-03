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
- **`2-areas/`**: Ongoing responsibilities (`2-areas/<area>/`), with 5 **mandatory** lowercase `kebab-case` subdirectories:
  - `daily-plans/`: `YYYY.MM.DD-daily-plan.md` (+ optional `00-daily-plans-index.md`).
  - `meetings/`: `YYYY.MM.DD-<slug>/` containing `YYYY.MM.DD-<slug>-notes.md` and/or immutable `YYYY.MM.DD-<slug>-transcript.<ext>` (matching parent folder prefix for globally unique wikilinks; optional `00-meetings-index.md`; app-created recordings/attachments excluded from casing errors).
  - `email/`: `YYYY.MM.DD/` containing `YYYY.MM.DD-email-summary.md` (or `YYYY.MM.DD-<account>-email-summary.md`) and `YYYY.MM.DD-<slug>-thread.md` (collisions: `YYYY.MM.DD-<slug>-2-thread.md`), matching parent `YYYY.MM.DD` date, plus optional immutable `.eml` payloads and `attachments/`. Optional `00-email-index.md` (and `YYYY.MM.DD-email-summary.md`) allowed at `2-areas/email/` root.
  - `calendar/`: week-ending `we-YYYY.MM.DD/` (Sunday ending Mon–Sun week) containing `we-YYYY.MM.DD-calendar-summary.md` (matching parent `we-YYYY.MM.DD`) and `YYYY.MM.DD-<slug>-event.md` (collisions: `YYYY.MM.DD-<slug>-2-event.md`), plus optional immutable `.ics` payloads and `attachments/`. Optional `00-calendar-index.md` (and `we-YYYY.MM.DD-calendar-summary.md`) allowed at `2-areas/calendar/` root.
  - `decisions/`: `YYYY.MM.DD-<decision-slug>.md` (+ optional `00-decisions-index.md`).
  - Optional/custom Areas: `daily-notes/` (optional, not mandatory; `YYYY.MM.DD-daily-note.md`) and any custom lowercase `kebab-case` `2-areas/<area>/`. Choose dates via [date/timezone rules](guide-frontmatter-schemas.md#date-meanings-and-configuration).
- **`3-resources/`**: Broad, reusable reference collections with 6 **mandatory** lowercase `kebab-case` subdirectories:
  - `glossary/`: mandatory `glossary.md` master table + optional flat singular `<term-slug>.md` atomic term notes with `aliases`, `avoid-synonyms`, SKOS relationships (`broader`, `related`, `contrasts-with`), and `context`/`steward` links ([glossary guide](guide-glossary.md)).
  - `people/`: roster `00-people-index.md`, per-person summary `<first-last>.md` at `3-resources/people/` root (`[[first-last]]`), and optional supporting folder `<first-last>/` alongside it (every `<first-last>/` folder requires a matching `<first-last>.md` summary).
  - `organization/`: hierarchical recursive org-unit folders (`00-organization-index.md`, `<unit>/00-<unit>-index.md`, `<unit>/<sub-unit>/00-<sub-unit>-index.md`, or `00-<parent>-<unit>-index.md` when disambiguating duplicate sub-unit names across branches, plus leaf `<unit>.md` / `<slug>.md` docs), bidirectionally wikilinked to `3-resources/people/<first-last>.md` (never duplicate people under `organization/`).
  - `rules/`: undated lowercase `kebab-case` `<slug>.md` vault policies (+ optional `00-rules-index.md`).
  - `templates/`: multi-format templates (`.md`, `.pptx`, `.docx`, `.xlsx`, etc.) using lowercase `kebab-case` `<kind>-template.<ext>` (+ optional `00-templates-index.md` and lowercase `kebab-case` subfolders).
  - `goals/`: `YYYY-goals.md`, `YYYY-q[1-4]-goals.md`, or lowercase `kebab-case` `<slug>.md` (+ optional `00-goals-index.md`).
  - Optional/custom collections (create or preserve when relevant): `technical-reference/`, `healthcare/`, `recruiters/`, or other explicitly authorized lowercase `kebab-case` resource folders; do not create a folder per micro-topic.
- **`4-archives/`**: Inactive items and completed/abandoned `Project` bundles.

## Area working folders

Keep `00-<area>-index.md` and Area-wide docs at `2-areas/<area>/`. Use purpose-specific working folders (e.g., `reporting/`) for coherent collections, not per note. Place finite efforts in `1-projects/` and link `project-index.md` from the Area MOC.

## Project working folders

Keep `project-index.md` at the project root, milestone files under `mN-<slug>/`, blockers under `blockers/`, and concrete collections (e.g., `evidence/contracts/`) as needed. Keep supporting prose beside what it explains; avoid generic `notes/` trees. Outside projects, keep attachments beside their owners per [navigation](guide-navigation.md#attachments).

## Source-record destinations

- Live email/calendar services govern current state; prefer source links + identifiers when no local snapshot is needed. Retain a native `Source Record` when requested, needed for evidence/offline use, or the only source; label as an observed snapshot.
- Route retained records to mandatory `2-areas/email/YYYY.MM.DD/` or `2-areas/calendar/we-YYYY.MM.DD/` Areas (linking from projects), reusing identical retained copies.
- Apply [date/timezone rules](guide-frontmatter-schemas.md#date-meanings-and-configuration) and [record-update handling](rule-source-records.md#source-record-identity-and-updates).

## Archive destinations

Move finished/cancelled/abandoned/superseded `Project` bundles intact to `4-archives/<project-folder>/` (never flatten, ZIP, or scatter). Place individual archived notes and snapshots directly in `4-archives/` (no category/year subfolders or `0-inbox/archive/`). Follow [archive workflow](guide-lifecycle.md#archive-workflow).

## Project identities

On `1-projects/YYYY.MM.DD-<slug>/` collision, append `-2`/`-3` (`skills/manage-file-operations/references/rule-safe-operations.md#identity-and-collisions`) to the folder slug (`YYYY.MM.DD-<slug>-2/project-index.md`).

## Validation and scaffolding

Run [validate_vault.py](../scripts/validate_vault.py) to verify or initialize a `vault_root`:
- `python "<skill-dir>/scripts/validate_vault.py" validate <vault_root> --json` checks mandatory top-level, Area, and Resource directories, lowercase `kebab-case` directories and authored `.md` filenames (plus all file extensions inside `3-resources/templates/`), and category naming rules. `.temp/`, external dot-folders (`.obsidian/`, `.git/`), files inside `attachments/`, and non-`.md` app-created/attachment files outside `3-resources/templates/` (other than `*-transcript.<ext>` in `meetings/`) are excluded from casing errors.
- `python "<skill-dir>/scripts/validate_vault.py" init <vault_root> --json` non-destructively creates missing mandatory directories, mandatory `3-resources/glossary/glossary.md`, and starter `3-resources/people/00-people-index.md` and `3-resources/organization/00-organization-index.md` (use `--no-seed-indexes` to skip optional people/organization indexes). Optional extra required Areas/Resources can be layered via `.nyssa-ai/agent-skills/config.json` (`user_home` -> `repo_root`, never inside `vault_root`).
