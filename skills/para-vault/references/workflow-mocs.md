# Workflow: Create, Curate, and Prune MOCs

> [!IMPORTANT] Scope Directive
> Owns creating, curating, splitting (L0 to L1), and pruning Maps of Content (`00-<area>-index.md`, `01-<subtopic>-index.md`) inside `vault_root`. Does NOT own general link/index audits (owned by `workflow-navigate.md`), filing captures (owned by `workflow-file.md`), moving files (owned by `manage-file-operations`), or archiving projects/notes (owned by `workflow-archive.md`).

Keep Area MOCs high-signal, scannable entry points rather than exhaustive file dumps. Run `python "<skill-dir>/scripts/validate_vault.py" sync-mocs <vault_root> --json` to generate/refresh L0 `00-<area>-index.md` files, split L1 `01-<subtopic>-index.md` maps at 15+ related notes without L0 duplication, link active `1-projects/*/project-index.md` files, and non-destructively prune dead links.

## 1. Create a MOC (L0 or L1)

1. Confirm the target is an Area (`2-areas/<area>/`) or justified collection — never create an Area-style MOC for a `Project` (projects use `project-index.md`) or a level-two map beneath L1 ([navigation rules](guide-navigation.md#maps-of-content-guides-to-related-notes)).
2. Choose the permanent undated filename at the Area root:
   - **L0 main map**: `00-<area>-index.md` (one per Area).
   - **L1 subtopic map**: `01-<subtopic>-index.md` only when requested or ~15+ related notes warrant grouping; link it from L0.
3. Author frontmatter with the [MOC schema](guide-frontmatter-schemas.md#map-of-content-moc) (`type: moc`, `created`, `document-maturity: draft`, `tags: []`).
4. Structure the body cleanly: short subject overview, grouped annotated links to key notes/active projects/subtopic maps, open questions, and related Area links.

## 2. Curate and split an existing MOC

1. Compare the MOC against current files in its Area (excluding `vault_root/.temp/` and external dot-folders).
2. Add missing high-value notes, active `Project` links, and brief annotations explaining *why* each link matters.
3. Do not duplicate L1 subtopic entries into L0; link the L1 map from L0 instead.
4. When one section grows past ~15 related notes, propose or create an L1 `01-<subtopic>-index.md` at the Area root and replace the bloated section in L0 with a single link to L1.

## 3. Prune a MOC

1. **Remove noise without deleting notes**: Pruning edits only the MOC — never delete underlying notes or move files unless separately authorized.
2. **Stale & archived targets**: Remove links to deleted items (after verifying they were not merely moved via [navigation](guide-navigation.md#general-index-scan)); move or relabel archived targets under a brief historical/archive note only if still useful, otherwise prune.
3. **Deduplicate & trim**: Collapse duplicate links, drop low-signal scratch/ephemeral entries, and fold an L1 subtopic map back into L0 (archiving the retired L1 map via [archive workflow](workflow-archive.md)) if it drops to only a few notes.
4. Preserve accepted policy assertions; if pruning changes established policy text, apply [protected revisions](rule-revisions.md#protected-revisions).

---

## Verification

Before reporting completion of any MOC create, curate, or prune task:
- [ ] Confirm created or updated MOCs conform to `type: moc` in [guide-frontmatter-schemas.md](guide-frontmatter-schemas.md#map-of-content-moc) with undated `00-*-index.md` / `01-*-index.md` filenames at Area root and zero L2 maps.
- [ ] Confirm all remaining links in the MOC resolve unambiguously to existing targets, with no duplicate L1 entries repeated in L0.
- [ ] Confirm pruning edited only the MOC(s) and left all underlying notes and files untouched.
- [ ] Confirm any retired L1 MOC was archived with provenance rather than silently deleted.
