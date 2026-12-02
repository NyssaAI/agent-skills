---
name: manage-file-operations
description: >-
  **UTILITY SKILL** — Safely move, rename, copy, import, or archive existing files and folders with collision handling, reference repair, and interrupted-operation recovery.
  USE FOR: "safely move files", "rename folder", "copy directory", "transfer files", "reorganize folders", "back up or archive files", "resolve destination collision", "resume interrupted file operation".
  DO NOT USE FOR: in-place text edits or spelling fixes, PARA vault classification (use `para-vault`), structured `daily-tasks` planning, check-ins, or work-record state mutations (use `daily-tasks`), or personal-voice text drafting (use `write-like-me`).
---

# Manage File Operations

> [!IMPORTANT] Scope Directive
> This skill defines safe filesystem operations (move, rename, copy, import, archive), collision handling, reference repair, and recovery for existing files and folders across `repo_root`, `runtime_root`, or `vault_root`. While it preserves `daily-tasks` `<!-- ref: UUID -->` and `## Definition of Done` markers intact during moves and renames, it does NOT own:
> - **PARA vault classification & lifecycle (`para-vault`)**: Route `vault_root` category placement, reconciliation, project archiving, and `Source Record` ingestion to **`para-vault`**.
> - **Structured work-record mutations & planning (`daily-tasks`)**: Route live planning sessions, check-ins, candidate-task acceptance, and structured `RecordKind` state mutations to **`daily-tasks`**.
> - **Personal-voice drafting & style maintenance (`write-like-me`)**: Route first-person communication drafting and `Writing Voice Profile` maintenance to **`write-like-me`**.

Complete the requested operation while preserving content and navigation. Follow
the user's instructions and applicable local conventions. If the host has not
loaded the [file-management foundation](references/foundation-file-management.md), read it before acting.

## 1. Establish the intended result

Identify the source items, requested operation, and destination within the active
`repo_root`, `runtime_root`, or `vault_root`. Never write user state or `.temp/`
scratch into `plugin_root`. Use the user's destination or the existing
organization; do not invent a new top-level scheme. Preserve names and
extensions unless renaming is part of the request. When a requested name depends
on dates or naming exceptions, read [naming guidance](references/rule-naming.md).

For a recognized `vault_root`, read shared vault conventions (`skills/para-vault/references/guide-vault-conventions.md`)
and, if placement is undecided, classification (`skills/para-vault/references/rule-classification.md`).
For vault moves, renames, and archives, apply the move checklist (`skills/para-vault/references/guide-navigation.md#move-checklist`).
For vault lifecycle and `Source Record` import semantics, compose with para-vault (`skills/para-vault/SKILL.md`).
Do not impose PARA categories on non-vault directories or load unrelated vault workflows.

## 2. Inspect identity and existing work

Inspect the sources, intended destinations, affected references, and existing
folder indexes or registers before changing anything. A matching name alone
does not establish identity. For an import, copy, occupied destination, or
uncertain identity, read [identity and collisions](references/rule-safe-operations.md#identity-and-collisions).

For a retry or evidence of a partially completed operation, first follow
[interrupted operations](references/rule-safe-operations.md#interrupted-operations).
Reuse verified completed work and perform only the missing steps.

## 3. Perform the operation

Never overwrite unrelated content. Preserve native file contents and a folder's
internal structure unless the requested task includes changing them. Keep
recoverable history for substantive revisions needed by the operation.

A copy or import retains its source. A move, rename, or archive relocates the
working item; retain a recoverable source or rollback path until verification
is complete. When staging disposable intermediate work or recovery copies under `.temp/`, follow [intermediate work isolation](references/rule-intermediate-work.md). When preserving or migrating frontmatter maturity metadata on prose documents, follow [document maturity guidance](references/guide-document-maturity.md). Use the existing archive location when archiving. Do not interpret
an operation as permission to delete other retained content or reorganize
unrelated items.

## 4. Verify content and navigation

Verify destination content against the source or recorded pre-operation state,
accounting for intentional changes. For a move, rename, or archive, repair
incoming links and relative links inside relocated content, and update existing
source and destination indexes or registers (preserving `<!-- ref: UUID -->` and
`## Definition of Done` item markers in `daily-tasks` work records).

For a copy or import, resolve outgoing links from the destination: links between
copied items should reach their copied counterparts, while links to items not
copied should retain their original targets. Adjust relative links in the copy
as needed; do not edit the source to make the copy work. Preserve existing links
and index entries pointing to the original unless the requested result calls
for changing them, and add the copy to the destination's existing index or
register. Verify the links resolve to the intended items, not merely to an
existing file with the same name.

Before removing a remaining working source for a move or archive, verify the
destination and affected references. If content diverges or verification fails,
preserve recoverable copies and report the unresolved difference; do not claim
completion or guess at lost evidence. Retain backups required by local policy.

## 5. Report the result

State the completed operations and final locations, including any collision
renames or reuse of existing items. Identify unresolved content or reference
issues and retained recovery copies that need attention. Report only the
verification actually performed.

---

## Verification

Before reporting completion of any file operation task:
- [ ] Verify destination files exist, are readable, and match expected contents or source hashes.
- [ ] For moves and renames, confirm that source items are only removed after destination verification succeeds.
- [ ] Confirm all affected relative links, wikilinks, and parent index files have been repaired.
- [ ] Confirm no unrelated files or directories were modified or removed.
