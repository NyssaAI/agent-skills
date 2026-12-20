---
id: C-04
kind: macro-flow
status: active
---

# C-04: Non-Destructive File Operations & Reference-Safe Link Repair

## Summary

Ensures file and folder moves, copies, renames, imports, and archives across `repo_root`, `runtime_root`, and `vault_root` preserve data integrity and navigable links. Operations inspect target collisions before writing, verify SHA-256 content hashes against `.temp/` rollback journals before removing sources, and repair relative Markdown links while keeping stable reference anchors intact.

## Core Model / Stages

- **Pre-Flight Inspection & Collision Resolution**: Compares source and destination content identity, preserves established filenames and `kebab-case` conventions (`YYYY.MM.DD-slug` only for true creation dates on time-bound deliverables), and resolves distinct colliding targets with `-2` or `-3` suffixes.
- **Transactional Execution & Rollback Journaling**: Stages batch operations through a `.temp/` rollback manifest, verifies destination SHA-256 digests after write, retains rollback copies on any mismatch, and skips already-verified items when resuming an interrupted run.
- **Reference-Safe Link & Index Repair**: Rewrites affected inbound and outbound relative Markdown links, wikilinks, and directory indexes on moves or renames (updating only outbound links on copies) while preserving `<!-- ref: UUID -->` and `<!-- id: UUID -->` comments byte-for-byte.

## Invariants & Rules

- Existing distinct files are never overwritten silently, and retained content is archived rather than deleted without explicit user authorization.
- Source files in move or archive operations are removed only after destination byte hashes and link repairs pass verification.
- Copy operations leave source files and inbound links to the original file untouched, rewriting only the new copy's outgoing relative links.
- Prose `Document Maturity` values carry forward unchanged across moves and renames.

## Participating Features

- [F-02.01: Enforce Non-Destructive File Operations and Collision Naming Rules](../features/f-02.01/feature.md): Enforces identity checks, collision suffixes, `kebab-case` naming, and `Document Maturity` preservation.
- [F-02.02: Execute Hash-Verified File Moves with Resumable Rollback Journals](../features/f-02.02/feature.md): Executes batch moves, copies, renames, and archives via SHA-256 verification and resumable `.temp/` journals.
- [F-02.03: Repair Relative Markdown Links and Stable Reference Anchors](../features/f-02.03/feature.md): Updates relative Markdown links, wikilinks, and indexes across moved or copied files without altering UUID reference comments.
- [F-03.02: Automate Deterministic Inbox Filing into Resolved PARA Destinations](../features/f-03.02/feature.md): Composes hash-verified moves, collision suffixes, and link repair when moving resolved `0-inbox/` captures into PARA folders.
- [F-03.03: Archive Vault Projects and Notes into Canonical Archive Locations](../features/f-03.03/feature.md): Composes intact directory moves, collision stops on `Project` folders, and link updates when moving items into or out of `4-archives/`.
