---
id: F-02.01
group: "02"
status: completed
---

# F-02.01 Enforce Non-Destructive File Operations and Collision Naming Rules

## Summary

Protect files and folders during moves, copies, renames, imports, and archives with content-identity checks, `-2` and `-3` collision suffixes, `.temp/` scratch isolation, and `Document Maturity` preservation.

## User Need

Users asking an agent to reorganize folders or import files need strict operational rules so existing distinct files are never silently overwritten, invented top-level directories are avoided, and knowledge-note maturity metadata survives relocation.

## Conceptual Context

- [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../../concepts/c-01-three-scope-configuration-and-storage-boundaries.md): Prevents writes to `plugin_root` and isolates intermediate staging inside `.temp/`.
- [C-04: Non-Destructive File Operations & Reference-Safe Link Repair](../../concepts/c-04-non-destructive-file-operations-and-link-repair.md): Enforces identity checks, collision suffixes, `kebab-case` naming, and `Document Maturity` preservation.

## Use Cases

None yet.

## Scope

- Enforce pre-write target inspection comparing content identity before any move, copy, rename, import, or archive across `repo_root`, `runtime_root`, or `vault_root`.
- Resolve distinct destination filename collisions with deterministic `-2` and `-3` suffixes while skipping redundant rewrites on verified identical retries.
- Preserve existing filenames, extensions, and local directory schemes unless renaming is requested; apply lowercase `kebab-case` for new items and use `YYYY.MM.DD-slug` prefixes only for true creation dates on time-bound deliverables.
- Retain rollback capability until destination verification passes, stage intermediate work in `.temp/`, and carry forward prose `Document Maturity` unchanged.

## Out of Scope

- PARA category classification (`F-03.01`) and structured `daily-tasks` state transitions.
- Unauthorized permanent deletion of retained user content (archive instead).

## Inputs

- Source paths, target destination paths, requested operation (`move`, `copy`, `rename`, `import`, `archive`), and active root boundaries.

## Outputs

- Relocated or copied files at verified destination paths with collision-safe names and preserved metadata.
- Clear summary of final paths, collision renames, and verified checks.

## Acceptance

- Colliding destination files with different bytes are never overwritten; the incoming item receives a `-2` or `-3` suffix while original bytes stay intact.
- Copy operations keep source files untouched, and move operations remove sources only after destination content is verified.
- Zero writes target `plugin_root`, and zero scratch files remain outside `.temp/`.

## Dependencies

- `F-00.01`
