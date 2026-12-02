# Vault Lifecycle

> [!IMPORTANT] Scope Directive
> Defines archiving, reactivation, intact `Project` bundle preservation, companion archive metadata, and provenance rules in `vault_root`. Does NOT own general moves (`manage-file-operations`) or schemas (`guide-frontmatter-schemas.md`).

## Archive workflow

- **Exclusions**: Do not auto-archive Area MOCs, `2-areas/daily-plans/`, active Area notes, or `3-resources/` without explicit user instruction. Revision snapshots preserve history without moving the active note.
- **Individual notes**: Move to `4-archives/` keeping filename (disambiguate on collision) and add `archived`, `archived-from`, and `archive-reason`. Archiving does not alter `document-maturity` or write `task-state`.
- **`Project` bundles**: Move completed/cancelled/abandoned/superseded projects intact to `4-archives/<project-folder>/` (preserving `project-index.md`, `mN-<slug>/`, `tN-<slug>.md`, `blockers/`, working folders, attachments, and DoD checklists; never flatten or ZIP). Stop on folder-name collision instead of merging. Add archive fields to `project-index.md` only.
- **Native `Source Record` / unchanged snapshots**: Leave bytes untouched and create a companion note `<archived-stem>-<ext>-archive-metadata.md` (`type: note`, `created`, `document-maturity: raw`, `canonical: false`, archive fields) linking to the item and noting it is historical evidence (embedded `canonical: true` flags confer no current authority). Reserve both paths before writing.
- **Canonical authority**: Archiving does not revoke canonical status on a completed project's authoritative record. For superseded truth, identify the successor and set `canonical: false` on the superseded note; resolve conflicts via [authority rules](guide-frontmatter-schemas.md#authority-and-tags).
- **Moves**: Follow [move checklist](guide-navigation.md#move-checklist). Preserve an unchanged snapshot before any metadata edit that would alter needed evidence.

## Reactivation

- **Destination**: Resolve current owner via user instruction or [classification](rule-classification.md#evaluation-order) (`archived-from` is provenance, not an automatic target). Move reactivated `Project` bundles intact without merging collisions.
- **Metadata**: Record prior `archived`, `archived-from`, and `archive-reason` as a dated body history entry before removing them from frontmatter. For native records, move the companion note, move archive fields into its body history, and update its link. Reactivation does not change `created`, `document-maturity`, or `canonical`.
- **Evidence copies**: Keep preserved originals unchanged; create a new working copy if needed and follow [protected revisions](rule-revisions.md#protected-revisions) before replacing `established` notes.
- **Navigation**: Follow [move checklist](guide-navigation.md#move-checklist), update active indexes, and relabel archive cross-references as reactivated.
