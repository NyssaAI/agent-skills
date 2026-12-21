---
id: F-02.02
group: "02"
status: completed
---

# F-02.02 Execute Hash-Verified File Moves with Resumable Rollback Journals

## Summary

Run batch file moves, copies, renames, and archives through a deterministic CLI that verifies SHA-256 digests, records `.temp/` rollback journals, and resumes interrupted runs safely.

## User Need

Agents performing multi-file reorganizations across repositories or large vaults need a deterministic transaction runner rather than fragile ad-hoc shell loops so partial failures roll back cleanly and interrupted batches resume without duplicating files.

## Conceptual Context

- [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../../concepts/c-01-three-scope-configuration-and-storage-boundaries.md): Stores rollback journals and staging manifests inside `.temp/` across Project (`repo_root`), Global runtime, or Vault (`vault_root`).
- [C-04: Non-Destructive File Operations & Reference-Safe Link Repair](../../concepts/c-04-non-destructive-file-operations-and-link-repair.md): Executes batch moves, copies, renames, and archives via SHA-256 verification and resumable `.temp/` journals.

## Use Cases

None yet.

## Scope

- Provide a stdlib-only Python capability package (`src/file_operations/`) and co-located skill CLI (`skills/manage-file-operations/scripts/file_ops.py`) supporting `plan`, `execute`, `resume`, and `rollback` subcommands.
- Compute pre-operation SHA-256 digests, detect identical retries versus distinct collisions (`-2`, `-3`), and reject any target path inside `plugin_root` or `.nyssa-ai/` inside `vault_root`.
- Write a JSON transaction journal and staged backup copies under `<active_root>/.temp/file-operations/<op-id>/` prior to mutating targets.
- Verify destination SHA-256 digests after write before removing move or archive sources, and preserve rollback backups if any hash check fails.

## Out of Scope

- PARA semantic classification (`F-03.01`) or in-place prose editing (`write-like-me`).

## Inputs

- Operation kind (`move`, `copy`, `rename`, `import`, `archive`), source/destination path mappings, active root path, and optional `--dry-run` or `--op-id` flags.

## Outputs

- Structured JSON execution report detailing planned actions, collision suffixes applied, verified SHA-256 digests, skipped idempotent matches, and `.temp/` journal location.

## Acceptance

- Simulated mid-batch failure leaves zero truncated destination files without matching `.temp/` rollback copies, and `file_ops.py rollback --op-id <id>` restores the exact pre-run filesystem state.
- Re-running `file_ops.py resume --op-id <id>` skips already-verified destinations without creating spurious `-2` duplicates and finishes remaining items.
- Any attempt to target `plugin_root` fails pre-flight before modifying a single file on disk.

## Dependencies

- `F-00.01`
- `F-02.01`
