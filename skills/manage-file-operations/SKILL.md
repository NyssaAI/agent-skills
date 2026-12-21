---
name: manage-file-operations
description: >-
  **UTILITY SKILL** — Move, rename, copy, import, or archive files and folders safely with collision checks, link repair, and recovery.
  USE FOR: "move files", "rename folder", "copy directory", "transfer files", "reorganize folders", "archive files", "resolve destination collision", "resume interrupted file operation".
  INVOKES: scripts/file_ops.py.
  DO NOT USE FOR: in-place edits, PARA classification (`manage-vault`), `daily-tasks` mutations (`daily-tasks`), or drafting (`write-like-me`).
---

# Manage File Operations

> [!IMPORTANT] Scope Directive
> Safe moves, renames, copies, imports, archives, collision resolution, link repair, and recovery across Project (`repo_root`), Global runtime, or Vault (`vault_root`). Does NOT own PARA classification (`manage-vault`), work-record mutations (`daily-tasks`), or drafting (`write-like-me`).

Read [foundation](references/foundation-file-management.md) if not injected.

## Procedure

1. **Plan**: Confirm sources, destination, and operation (never write to `plugin_root`; compose with `manage-vault` in `vault_root`).
2. **Inspect**: Check identity, links, indexes, collisions, naming, and retries via [safe operations](references/rule-safe-operations.md).
3. **Execute**: Never overwrite unrelated files. Run [file_ops.py](scripts/file_ops.py) (`plan`, `execute`, `resume`, `rollback`); stage scratch in `.temp/`; preserve maturity via [document maturity](references/guide-document-maturity.md).
4. **Verify**: Check destination bytes before removing sources. Repair links/indexes (`<!-- ref: UUID -->` intact); for copies, update only the copy's outgoing links.
5. **Report**: State final paths, renames, reused work, and verified checks only.

## Examples

- **Move**: Relocate `docs/guide.md`, verify bytes, repair links, delete source.
- **Retry**: Skip verified matches; finish missing files.

## Troubleshooting

- **Collision**: Compare identity; apply `-2`/`-3` suffix.
- **Mismatch**: Keep rollback copies; report difference.

## Verification

- [ ] Destination files match expected content or source hashes.
- [ ] Sources removed only after destination and link checks pass.
- [ ] Links and indexes repaired; unrelated files untouched.
