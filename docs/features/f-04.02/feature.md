---
id: F-04.02
group: "04"
status: completed
---

# F-04.02 Generate and Synchronize Area Maps of Content Automatically

## Summary

Create, refresh, split (L0 `00-<area>-index.md` to L1 `01-<subtopic>-index.md` at 15+ related notes without L2 nesting or duplication), and prune Area and Resource Maps of Content while linking active `Project` indexes.

## User Need

As notes and projects accumulate across `2-areas/` and `3-resources/`, users need automatic `Map of Content (MOC)` indexing that keeps `00-*-index.md` and `01-*-index.md` entrypoints accurate, splits oversized sections cleanly, and prunes broken or archived links without hand-maintaining index lists.

## Conceptual Context

- [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md): Creates, curates, splits (L0 to L1), and prunes `00-<area>-index.md` and `01-<subtopic>-index.md` Maps of Content deterministically.

## Use Cases

None yet.

## Scope

- Add a deterministic `sync-mocs` subcommand inside `src/manage_vault/` and `manage-vault`'s bundled CLI supporting `--area`, `--all`, `--split-threshold` (default `15`), and `--dry-run` modes.
- Create or refresh permanent undated L0 `00-<area>-index.md` files (`type: moc`, `created`, `document-maturity: draft`, `tags: []`) at `2-areas/<area>/` and eligible `3-resources/<collection>/` roots, grouping member notes with short title annotations and linking active `1-projects/*/project-index.md` records associated with that Area.
- Enforce MOC topology invariants: never generate Area-style `00-*-index.md` MOCs inside `1-projects/` (which own `project-index.md`), never create L2 maps beneath L1, and never duplicate L1 child note links inside the parent L0 map once linked to `01-<subtopic>-index.md`.
- Split (or propose in `--dry-run`) an L1 `01-<subtopic>-index.md` at the Area root when a subtopic folder or tag cluster reaches 15+ related notes, fold sparse L1 maps (<= 3 notes) back into L0 by archiving the retired L1 map via `F-03.03` rather than deleting it, and prune dead or archived links from MOC bodies while leaving all underlying notes untouched.

## Out of Scope

- Deleting or moving underlying member notes during MOC pruning.
- Modifying `established` policy prose inside `canonical: true` MOCs without user confirmation.

## Inputs

- Target `vault_root`, optional Area or Resource collection filter, split threshold (default `15`), and `--dry-run` flag.

## Outputs

- Created or updated L0 `00-*-index.md` and L1 `01-*-index.md` Maps of Content (or unified diff preview in `--dry-run`) plus a JSON indexing report counting added links, split L1 maps, pruned stale links, and active `Project` cross-links.

## Acceptance

- Running `sync-mocs` on an Area with 18 related subtopic notes generates `00-<area>-index.md` linking `01-<subtopic>-index.md`, places the 18 note links in L1 with zero duplicate child links repeated in L0, and creates zero L2 maps.
- Running `sync-mocs` never creates `00-*-index.md` inside `1-projects/` and never deletes or modifies any underlying member note when pruning broken or archived links.
- All generated and updated MOCs pass `validate_vault.py validate <vault_root> --check-frontmatter --check-links` with zero errors.

## Dependencies

- `F-03.03`
- `F-04.03`
- `F-04.04`
