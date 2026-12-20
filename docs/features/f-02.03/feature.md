---
id: F-02.03
group: "02"
status: completed
---

# F-02.03 Repair Relative Markdown Links and Stable Reference Anchors

## Summary

Rewrite affected relative Markdown links, wikilinks, and directory indexes across moved or copied files while preserving `<!-- ref: UUID -->` and `<!-- id: UUID -->` anchors untouched.

## User Need

Knowledge workers and developers moving Markdown notes, guides, or project folders need every inbound and outbound link updated deterministically so reorganizing directories never leaves dead links or corrupted task/reference IDs.

## Conceptual Context

- [C-04: Non-Destructive File Operations & Reference-Safe Link Repair](../../concepts/c-04-non-destructive-file-operations-and-link-repair.md): Updates relative Markdown links, wikilinks, and indexes across moved or copied files without altering UUID reference comments.

## Use Cases

None yet.

## Scope

- Scan Markdown files within the bounded scope (`repo_root` or `vault_root`, skipping `.git/`, `.temp/`, and fenced code blocks) to map relative `[text](path#anchor)` links and `[[wikilinks]]` affected by a move, rename, or copy.
- For `move`, `rename`, and `archive` operations, rewrite both inbound links from peer documents and outbound relative links inside relocated documents, preserving `#anchor` fragments.
- For `copy` operations, leave inbound links pointing to the original source document untouched and rewrite only the new copy's outgoing relative links.
- Preserve inline `<!-- ref: UUID -->` and `<!-- id: UUID -->` HTML anchors byte-for-byte across all modified lines.

## Out of Scope

- Rewriting external `https://` URLs or mutating code literals inside fenced code blocks.

## Inputs

- Source-to-destination path mapping from `file_ops.py`, operation type (`move` vs. `copy`), and scan root (`repo_root` or `vault_root`).

## Outputs

- Updated Markdown files with repaired relative paths and wikilinks plus a JSON summary of rewritten link locations.

## Acceptance

- Moving a Markdown file two directory levels deeper updates all peer relative links to that file and all relative links out of that file with zero broken targets.
- Copying a Markdown file to a new directory leaves peer links to the original file unchanged while adjusting the copy's outgoing relative links.
- Every `<!-- ref: UUID -->` and `<!-- id: UUID -->` token and fenced code block inside edited Markdown files remains byte-identical before and after link repair.

## Dependencies

- `F-02.01`
- `F-02.02`
