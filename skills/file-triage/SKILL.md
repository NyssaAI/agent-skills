---
name: file-triage
description: >-
  **ORCHESTRATOR SKILL** - Classify, rename, and route unfiled captures from a vault inbox, Downloads folder, or drop directory into the user's Vault Scope (`vault_root`) using their active spanning-tree Vault Folder Schema (`para`, `standard`, or `custom`).
  USE FOR: "triage my inbox", "triage files in Downloads", "sort these unfiled files", "where does this file belong", "process incoming captures", "classify and file batch", "preview file triage plan".
  INVOKES: references/workflow-*.md, scripts/triage_files.py.
  DO NOT USE FOR: known-destination file moves or renames (`manage-file-operations`), vault schema setup, MOC curation, glossary maintenance, or project archiving (`manage-vault`), live daily planning or task acceptance (`daily-tasks`), or personal voice drafting (`write-like-me`).
---

# File Triage

> [!IMPORTANT] Scope Directive
> Schema-driven intake and classification orchestrator for `Vault Scope` (`vault_root`). Inspects unfiled captures in `roles.inbox` or external drop folders (such as `~/Downloads`), evaluates destination nodes across the active spanning-tree Vault Folder Schema (`para`, `standard`, or `custom`), previews a tabular dry-run routing plan, and executes hash-verified moves with MOC and link updates. Does NOT own known-path moves (`manage-file-operations`), vault schema/MOC/archive governance (`manage-vault`), task scheduling (`daily-tasks`), or voice drafting (`write-like-me`).

## Routing & Workflows

- **Preview or run batch triage (`roles.inbox` or drop folder)**: [triage-batch](references/workflow-triage-batch.md) & [scoring](references/rule-schema-matching.md) (`python3 "<skill-dir>/scripts/triage_files.py" plan <source_dir> --vault-root <vault_root>`)
- **Single-file placement check ("where does this belong?")**: [classify-single](references/workflow-classify-single.md) (`python3 "<skill-dir>/scripts/triage_files.py" explain <file_path> --vault-root <vault_root>`)
- **Triage `.eml`, `.ics`, transcripts & binary attachments**: [source-records](references/workflow-source-records.md) & [payloads](references/rule-payload-preservation.md)
- **Propose new topic or dated-topic folder during triage**: [new-topic](references/workflow-new-topic.md) (`triagePolicy.autoCreateTopicFolders`: `confirm` | `allow` | `deny`)
- **Guides & schema contract**: [triage signals guide](references/guide-triage-signals.md), [frontmatter handoff guide](references/guide-frontmatter-handoff.md)

## Classification & Execution Protocol

1. **Resolve Active Vault Schema (4-Layer Precedence)**:
   - Resolve `vault_root` and its spanning-tree schema in strict order: explicit CLI/task parameter -> Project `./.nyssa-ai/vaults.json` -> Global `~/.nyssa-ai/shared/vaults.json` -> shipped preset (`para` or `standard`). Never read or write `.nyssa-ai/` inside `vault_root`.
2. **Evaluate Spanning-Tree Nodes in Schema `order`**:
   - Honor an explicit user destination or frontmatter `filing-hint` first.
   - Otherwise walk candidate nodes from root (`parentId: null`) to children in ascending `order`, scoring file metadata, body cues, Ubiquitous Language glossary terms (`roles.glossary`), `purpose`, `contentSignals`, `excludeWhen`, `nodeKind` (`static`, `dated-topic`, `topic`, `date-bucket`), and `fileNamingPattern`.
   - Enforce `conventions.singleWorkingHome` (one active destination per item; zero `inbox/archive/` shadow duplicates).
3. **Preview Tabular Dry-Run Plan Before Mutating Files**:
   - Present a Markdown table (`Source`, `Detected Kind & Signals`, `Proposed Destination`, `Proposed Filename`, `Confidence & Policy Action`) and wait for approval whenever `autoCreateTopicFolders` is `"confirm"`, collisions exist, or confidence is below threshold.
   - Apply `triagePolicy.onAmbiguous`: hold unresolved items in `roles.inbox` (`"hold-in-inbox"`) or ask a targeted question (`"ask-user"`). Uncertainty is never grounds for routing to `roles.archives`.
4. **Apply Non-Destructively & Hand Off**:
   - Use lowercase `kebab-case` for new folders and filenames, applying `YYYY.MM.DD-<slug>` with the true creation or event date (never the import date) on `dated-topic` folders and dated deliverables.
   - Preserve raw bytes unchanged on `preserveRawBytes: true` nodes and `Source Record` files (`.eml`, `.ics`, transcripts, PDFs, media). On Markdown notes, fold inbox-only `filing-hint` and `context` into body prose before removing those keys; never auto-promote `document-maturity` or `canonical`, and never fabricate unaccepted `daily-tasks` `RecordKind` tasks (surface candidate action items to the user instead).
   - Execute hash-verified moves by default (`--copy` optional for external drop folders), collision checks, `.temp/` rollback journaling, and link repair via `manage-file-operations`, then refresh owning MOCs (`moc` defaults to `true` when omitted on nodes without `indexFile`) via `manage-vault`.

## Verification

- [ ] Active vault schema resolved via 4-layer precedence; zero `.nyssa-ai/` files created inside `vault_root`.
- [ ] Tabular dry-run triage plan shown before mutating files on ambiguous, colliding, or new-folder items; unresolved captures remain in `roles.inbox` (never dumped into `roles.archives` or `inbox/archive/`).
- [ ] All created folders and renamed files use lowercase `kebab-case` (`YYYY.MM.DD-<slug>` uses true creation/event dates); `preserveRawBytes` payloads match original SHA-256 digests.
- [ ] Destination MOCs and relative links resolve cleanly, and `validate_vault.py validate <vault_root>` passes with zero errors.
