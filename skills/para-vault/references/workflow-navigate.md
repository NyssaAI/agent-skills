# Workflow: Maintain Vault Navigation

> [!IMPORTANT] Scope Directive
> This workflow handles reviewing and repairing `vault_root` indexes, `project-index.md` files, `Daily Plan` task links, registers, and wikilinks. It does NOT own creating, curating, or pruning Maps of Content (owned by `workflow-mocs.md`), reorganizing vault content (owned by `workflow-file.md`), executing file renames/moves (owned by `manage-file-operations`), or revising note authority (owned by `workflow-reconcile.md`).

Review or repair the requested collection's navigation in `vault_root` without reorganizing its contents.

1. Resolve the request's scope and whether it is review-only. Read [shared vault conventions](guide-vault-conventions.md) for accepted rules and scan exclusions (`.temp/` and external tool dot-folders; `vault_root` never contains `.nyssa-ai/`).
2. Read [navigation guidance](guide-navigation.md) and follow its **general index scan**: discover MOCs (`00-*-index.md`, `01-*-index.md`), `project-index.md` files (and existing legacy `*-index.md` project indexes), `2-areas/daily-plans/YYYY.MM.DD-daily-plan.md` task references, and working-folder registers by role, compare entries with actual content, and establish target identity before proposing a repair. Begin with the named collection; widen only when requested or the affected scope cannot be bounded.
3. For repair requests, fix links, annotations, useful missing entries, and duplicates within scope while preserving `<!-- ref: UUID -->` and Carried Selection (`↺`) markers on structured work records. Preserve uncertain entries with an explanation. For review-only requests, report findings without modifying files. If creating a justified map, use the [MOC schema](guide-frontmatter-schemas.md#map-of-content-moc).
4. Verify intended targets, including headings and blocks; report scanned collections, changes, remaining ambiguity, and inaccessible scope.

Known moves use the [move checklist](guide-navigation.md#move-checklist), composed with manage-file-operations (`skills/manage-file-operations/SKILL.md`); they do not require an audit of every index. Copy/import links follow that skill's copy rules, retaining original references and resolving links from the copy.

Routine navigation edits do not need a proposal. If an edit changes accepted assertions or policy, apply [protected revisions](rule-revisions.md#protected-revisions). This workflow runs when requested or needed for the current task; it is not a background monitor.

---

## Verification

Before reporting completion of any vault navigation review or repair:
- [ ] For review-only requests, confirm zero files or directories in `vault_root` were modified, created, or removed.
- [ ] Confirm repaired markdown links and wikilinks resolve unambiguously to existing target files, headings, and blocks within scope (excluding `vault_root/.temp/` and external tool dot-folders).
- [ ] Confirm `<!-- ref: UUID -->` anchors, Carried Selection (`↺`) markers, `project-index.md` links, and `2-areas/daily-plans/` references remain intact.
- [ ] Confirm uncertain or unverified links were preserved and reported rather than guessed or deleted, and run [validate_vault.py](../scripts/validate_vault.py) to verify mandatory directories and lowercase `kebab-case` naming when auditing vault structure.
