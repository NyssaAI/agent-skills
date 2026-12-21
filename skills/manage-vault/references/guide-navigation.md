# Navigation and Attachments

> [!IMPORTANT] Scope Directive
> Defines Maps of Content (MOCs), `project-index.md`, `Daily Plan` links, wikilink formats, move checklists, index scans, and attachments in `vault_root`. Does NOT own general moves (`manage-file-operations`) or schemas (`guide-frontmatter-schemas.md`).

Apply only where `vault_root` uses these collection roles; never force PARA folders in non-PARA workspaces.

## Maps of Content: guides to related notes

- **Main Area MOC (L0)**: One per Area at root: `00-<area>-index.md` (`type: moc`, no date prefix). Introduces the Area and links notes, active projects, and subtopic maps.
- **Subtopic MOC (L1)**: Optional `01-<subtopic>-index.md` at Area root when requested or ~15+ related notes warrant it. Linked from L0.
- **No L2 maps**: Never nest maps beneath L1; rethink boundaries instead.
- **Project index**: `project-index.md` at `1-projects/YYYY.MM.DD-<slug>/` (preserving existing `1-projects/<slug>/` or legacy `*-index.md`). Holds outcome, `state`, optional `target_date`, milestone/task/blocker tables (`<!-- ref: UUID -->`), and key collections. Do not add a separate Area-style MOC for a project.
- **Daily Plans**: `2-areas/daily-plans/YYYY.MM.DD-daily-plan.md` links directly to `1-projects/` tasks/blockers with `<!-- ref: UUID -->` and Carried Selection (`↺`); needs no MOC unless requested.
- **People, Organization & Glossary (`3-resources/`)**: `3-resources/people/00-people-index.md` indexes `<first-last>.md` dossiers (with optional `<first-last>/` supporting folders). `3-resources/organization/00-organization-index.md` and recursive `<unit>/00-<unit>-index.md` (or `00-<parent>-<unit>-index.md` on duplicate sub-unit names) link bidirectionally to `[[first-last]]` without duplicating people under `organization/`. `3-resources/glossary/glossary.md` indexes business terms, and atomic `<term-slug>.md` notes declare `aliases:` so short wikilinks resolve synonyms cleanly.
- **Wikilink uniqueness**: Repeat date prefixes on dated files (`YYYY.MM.DD-<slug>-notes.md`, `YYYY.MM.DD-email-summary.md`, `YYYY.MM.DD-<slug>-thread.md`, `we-YYYY.MM.DD-calendar-summary.md`, `YYYY.MM.DD-<slug>-event.md`, `YYYY.MM.DD-<decision-slug>.md`) so short wikilinks stay globally unique across recurring meetings and days.

## Index ownership and links

- Update the owning Area MOC or `project-index.md` when adding meaningful work; do not duplicate L1 entries into L0. Link `Project` indexes from their owning Area MOC and `Source Record` files from relevant projects. Update existing indexes in `3-resources/`, `0-inbox/`, `4-archives/` only if present.
- Use short wikilinks only when unambiguous; otherwise use `vault_root`-relative wikilinks (`[[2-areas/bookkeeping/00-bookkeeping-index|Bookkeeping]]`) or escaped table pipes (`[[m1-design/t1-spike\|Architecture spike]] <!-- ref: UUID -->`). Link native `Source Record` files with relative Markdown links including extension.

## Move checklist

For every move, rename, or archive (including intact `Project` bundles):
1. Locate source/destination MOCs, `project-index.md`, `2-areas/daily-plans/`, registers, and inbound references (exclude `.temp/`, external dot-folders, and immutable originals/snapshots).
2. Update source and destination indexes, preserving `<!-- ref: UUID -->` and `↺` markers; keep cross-references where useful without inventing new indexes.
3. Repair inbound links, outgoing relative links, attachment links, and moved bundle links; update stale location/archive labels.
4. Verify destination bytes and resolved links (including headings/blocks), re-scan for missed old paths (preserving intentional `archived-from`), then remove remaining working sources.

## General index scan

Run when requested or when out-of-band moves broke unknown links (bound to named collection unless vault-wide requested):
- Discover indexes via `00-*-index.md`, `01-*-index.md`, `project-index.md`, `type: moc|project`, `2-areas/daily-plans/*.md`, and working registers.
- Flag broken/ambiguous targets, stale status descriptions, duplicates, and missing key entries.
- Re-target missing items only via UUID (`id` / `<!-- ref: UUID -->`), content, or move provenance — never filename alone. Report findings without editing on review-only requests; keep uncertain entries with notes.

## Attachments

Store attachments per folder conventions (`inputs/`/`outputs/` in projects, or beside Area/Resource owners) using kebab-case names with original extensions (no date prefix required). Link via `[[file.pdf]]` (or `vault_root`-relative when ambiguous), or via index/companion notes for native `Source Record` owners. Preserve bytes, apply collision rules (`skills/manage-file-operations/references/rule-safe-operations.md#identity-and-collisions`) and [source identity](rule-source-records.md#source-record-identity-and-updates), and repair links on moves without deleting shared attachments.
