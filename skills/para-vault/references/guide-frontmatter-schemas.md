# Frontmatter Schemas

> [!IMPORTANT] Scope Directive
> Defines YAML frontmatter schemas, frontmatter roles (`RecordKind` work records vs. knowledge notes), `document-maturity`, `state`, canonical authority precedence, and date rules in `vault_root`. Does NOT own classification (`rule-classification.md`) or folder layout (`guide-folder-conventions.md`).

Two distinct frontmatter roles govern `vault_root` (scratch in `.temp/` and immutable originals/native `.eml`/`.ics` payloads are exempt):
1. **Knowledge & Resource Notes** (`2-areas/` non-plan notes, `3-resources/`, MOCs): `type` (`note` | `moc`), `created` (`YYYY-MM-DD`), `document-maturity` (`raw` | `draft` | `reviewed` | `established`).
2. **Structured Work Records (`RecordKind`)**: `type` (`project` | `milestone` | `task` | `blocker` | `daily-plan`) governed by `state` (no `document-maturity` required; never write retired `task-state`).

Calendar dates use `YYYY-MM-DD`; UTC timestamps use `YYYY-MM-DDTHH:MM:SSZ`; filename prefixes use `YYYY.MM.DD`. Optional `tags` omit `#`.

## Field meanings

`type` identifies the record role independently of maturity, `state`, `canonical`, folder, or tags (e.g., procedures use `type: note` with `tags: [procedure]`).

### `Document Maturity` (knowledge & resource notes)

| `document-maturity` | Meaning |
| :--- | :--- |
| `raw` | Captured, unchecked (may already be filed) |
| `draft` | In progress, incomplete or provisional |
| `reviewed` | Checked for clarity, completeness, and evidence |
| `established` | Accepted as reliable; protected from casual edits |

Set from actual review/acceptance (`developing`/`refining` are unsupported). For templates, see `skills/manage-file-operations/references/guide-document-maturity.md`.

### `state` (`RecordKind` work records)

| `type` | Path | Allowed `state` |
| :--- | :--- | :--- |
| `project` | `1-projects/YYYY.MM.DD-<slug>/project-index.md` | `not-started` \| `in-progress` \| `completed` \| `cancelled` |
| `milestone` | `1-projects/<project>/mN-<slug>/mN-<slug>.md` | `not-started` \| `in-progress` \| `completed` \| `cancelled` |
| `task` | `1-projects/<project>/[mN-<slug>/]tN-<slug>.md` | `not-started` \| `in-progress` \| `completed` \| `cancelled` |
| `blocker` | `1-projects/<project>/blockers/bN-<slug>.md` | `open` \| `resolved` |
| `daily-plan` | `2-areas/daily-plans/YYYY.MM.DD-daily-plan.md` | Snapshot (`timezone`, `date`, `created_at`, `↺` rows) |

### Legacy metadata compatibility

- **Legacy `status`**: Read as maturity only when `document-maturity` is absent and `status` is `raw|draft|reviewed|established`. Never treat operational values (`open`, `completed`) as maturity; report conflicts rather than picking silently.
- **Retired `task-state` / `*-state`**: Read-only awareness on legacy files; never write on new or migrated records.
- **Migration gate**: Rename legacy fields only with explicit user authorization, preserving dates, `canonical`, `state`, DoD, and history.

### Authority and tags

- `canonical` defaults to `false`; set `canonical: true` only with explicit user designation (independent of `established`).
- **Competing canonical docs** (same purpose): Most recently designated wins using documented designation date/time (not `created`, mtime, or filename date). Exclude immutable archive snapshots even if they contain `canonical: true`; completed projects may remain canonical for their own scope. Ask only if an unresolved tie blocks the task.
- **Tags**: Keep cross-folder (`decision`, `policy`, `procedure`, `reference`, `analysis`); preserve existing tags and avoid duplicating folder, `type`, `state`, `document-maturity`, or `canonical`.

## Date meanings and configuration

| Date | Meaning |
| :--- | :--- |
| `created` / `created_at` | First-authored date/UTC timestamp; never reset on move/edit |
| `Project` / `Daily Plan` prefix | Project creation date / planned local day |
| Email prefix & day folder | `2-areas/email/YYYY.MM.DD/YYYY.MM.DD-email-summary.md` & `YYYY.MM.DD-<slug>-thread.md` (received date incoming, sent date outgoing; disclose sent fallback; keep in `0-inbox/` if unknown) |
| Calendar prefix & week folder | `2-areas/calendar/we-YYYY.MM.DD/we-YYYY.MM.DD-calendar-summary.md` & `YYYY.MM.DD-<slug>-event.md` / `.ics` (event `DTSTART` or exception start; Sunday ending that Mon–Sun week) |
| Meeting folder & files | `2-areas/meetings/YYYY.MM.DD-<slug>/YYYY.MM.DD-<slug>-notes.md` & `YYYY.MM.DD-<slug>-transcript.<ext>` (meeting date) |
| Decisions & Goals | `2-areas/decisions/YYYY.MM.DD-<decision-slug>.md` (decision date); `3-resources/goals/YYYY-goals.md` or `YYYY-q[1-4]-goals.md` |
| Other document prefix | Production date (signing/publication/creation) per `rule-safe-operations.md#naming-and-dates`; never invent |
| `target_date` / `archived` | Optional agreed target date / date entered `4-archives/` |

Resolve filing timezone: task override -> accepted vault rules (`3-resources/rules/`) / config -> user timezone (ask if unknown could shift the date; all-day events keep stated date). Never write `.nyssa-ai/` in `vault_root`; persist vault-level rules in `3-resources/rules/` ([shared conventions](guide-vault-conventions.md)).

## Stable note

```yaml
---
type: note
created: YYYY-MM-DD
document-maturity: established
tags: []
---
```

## Draft note

```yaml
---
type: note
created: YYYY-MM-DD
document-maturity: draft
tags: [analysis]
---
```

## Map of Content (MOC)

Area (`00-<area>-index.md`) or subtopic (`01-<subtopic>-index.md`) guide ([navigation](guide-navigation.md#maps-of-content-guides-to-related-notes)):

```yaml
---
type: moc
created: YYYY-MM-DD
document-maturity: draft
tags: []
---
```

## Project index

Root of `1-projects/YYYY.MM.DD-<slug>/project-index.md` (preserve existing `id`, `owner`, `assignee`, timestamps, `target_date`, and `<!-- ref: UUID -->` tables):

```yaml
---
type: project
title: "Project Title"
state: not-started
created: YYYY-MM-DD
tags: []
---
```

## Work records

All structured records use `id`, `type`, `title`, `state` (for `milestone`/`task`/`blocker`), `owner`, `project_id`, `created_at`, `updated_at` (never `task-state`). Embed `## Definition of Done` (`- [ ] Criterion <!-- id: UUID -->`) on milestones and tasks; preserve `My work`/`Delegated work`/`Follow-up work` tables, `↺`, and `<!-- ref: UUID -->` on `daily-plan`:

```yaml
# milestone (mN-<slug>/mN-<slug>.md) | task ([mN-<slug>/]tN-<slug>.md) | blocker (blockers/bN-<slug>.md)
---
id: RECORD_UUID
type: task # milestone | task | blocker
title: "Title"
state: not-started # blocker uses open | resolved
owner: "owner@example.com"
project_id: "PROJECT_UUID"
milestone_id: "MILESTONE_UUID" # optional on task
created_at: "YYYY-MM-DDTHH:MM:SSZ"
updated_at: "YYYY-MM-DDTHH:MM:SSZ"
---
```

`daily-plan` (`2-areas/daily-plans/YYYY.MM.DD-daily-plan.md`): `id`, `type: daily-plan`, `title`, `timezone`, `date`, `created_at`, `updated_at`.

## Inbox-only intent fields

`0-inbox/` captures may carry `filing-hint`, `context`, and `source`. Transfer substantive context/attribution into the note body before removing routing hints on filing.

## Canonical rules note

Use `document-maturity: established` and `canonical: true` (`tags: [policy]`) only after explicit user designation ([protected revisions](rule-revisions.md#protected-revisions)).

## Glossary term note

Atomic term notes in `3-resources/glossary/<term-slug>.md` use `type: note`, `created`, `document-maturity`, `tags: [glossary]`, plus `aliases`, `avoid-synonyms`, `broader`, `related`, `contrasts-with`, `context`, and `steward` per [glossary guide](guide-glossary.md).

## Archive fields

Add to individually archived notes, `project-index.md` for intact `Project` bundles, or companion metadata notes for native records/snapshots ([lifecycle](guide-lifecycle.md#archive-workflow)):

```yaml
archived: YYYY-MM-DD
archived-from: 2-areas/area-name/original-note.md
archive-reason: superseded # completed | cancelled | stale | abandoned
```

On [reactivation](guide-lifecycle.md#reactivation), move values to dated body history and remove from frontmatter.
