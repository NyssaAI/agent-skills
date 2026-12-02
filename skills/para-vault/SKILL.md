---
name: para-vault
description: >-
  **ORCHESTRATOR SKILL** — Manage the full PARA knowledge and work-record vault lifecycle (Projects, Areas, Resources, Archives) inside `vault_root`.
  USE FOR: "file this note into PARA", "process vault inbox", "organize my PARA vault", "reconcile vault documents", "propose note revision", "archive this project", "reactivate archived note", "check vault navigation", "repair broken MOC links", "import calendar/email records into vault".
  DO NOT USE FOR: live `daily-tasks` planning sessions, check-ins, action-item extraction, or structured task/milestone/blocker authoring (use `daily-tasks`), standalone filesystem moves, renames, or copies outside PARA vault classification (use `manage-file-operations`), or personal-voice email/communication drafting and style emulation (use `write-like-me`).
---

# PARA Vault Manager

> [!IMPORTANT] Scope Directive
> This is the Sibling Facade Skill and orchestrator for PARA knowledge and work-record vault management inside `vault_root`. It routes vault operations through internal progressive workflows and references, aligned directly with `daily-tasks` for `1-projects/` and `2-areas/daily-plans/`. Cross-plugin and sibling routing boundaries:
> - **Live planning, check-ins & structured work-record authoring (`daily-tasks`)**: Route live `daily-tasks` planning sessions, daily-plan selection, check-ins, unaccepted action-item extraction, and structured `task`/`milestone`/`blocker` authoring to **`daily-tasks`**.
> - **Standalone filesystem operations (`manage-file-operations`)**: Route standalone non-destructive filesystem moves, renames, and copies outside PARA vault classification to **`manage-file-operations`**.
> - **Personal-voice drafting & style emulation (`write-like-me`)**: Route first-person email/communication drafting and personal-voice style emulation to **`write-like-me`**.

---

## The PARA Vault Lifecycle

```text
PARA Vault Architecture (vault_root)
│
├── 1. Placement & Record Import
│   ├── Inbox Capture Filing & Classification ──> references/workflow-file.md
│   └── Source Records (Email/Calendar) ────────> references/workflow-import-records.md
│
├── 2. Maintenance & Revisions
│   ├── Document Reconciliation ────────────────> references/workflow-reconcile.md
│   └── Navigation, Indexes & MOCs ─────────────> references/workflow-navigate.md
│
└── 3. Lifecycle Transitions
    └── Project Archiving & Reactivation ───────> references/workflow-archive.md
```

---

## Triage Matrix: Selecting the Action Runbook

Match the user's intent to the appropriate workflow:

| User Intent / Request | Target Runbook | Execution Steps Summary | Supporting References |
| :--- | :--- | :--- | :--- |
| **File notes, process `0-inbox/`, create `Project`** | [`references/workflow-file.md`](references/workflow-file.md) | Classify into `PARA Category` (`1-projects/` $\rightarrow$ `2-areas/` $\rightarrow$ `3-resources/` $\rightarrow$ `4-archives/`), file `Inbox Capture` items without `0-inbox/archive/` duplicates, and update parent indexes. | [`references/rule-classification.md`](references/rule-classification.md)<br>[`references/guide-folder-conventions.md`](references/guide-folder-conventions.md)<br>[`references/guide-vault-conventions.md`](references/guide-vault-conventions.md)<br>[`references/guide-frontmatter-schemas.md`](references/guide-frontmatter-schemas.md) |
| **Reconcile notes or propose/apply revisions** | [`references/workflow-reconcile.md`](references/workflow-reconcile.md) | Inspect authority (`canonical: true`) and `document-maturity`, preserve valid `daily-tasks` `RecordKind` work records intact, draft sibling proposals for unapproved protected changes, or snapshot prior accepted versions to `4-archives/`. | [`references/rule-revisions.md`](references/rule-revisions.md)<br>[`references/guide-frontmatter-schemas.md`](references/guide-frontmatter-schemas.md)<br>[`references/guide-vault-conventions.md`](references/guide-vault-conventions.md) |
| **Archive or reactivate projects/notes** | [`references/workflow-archive.md`](references/workflow-archive.md) | Relocate completed `Project` bundles intact to `4-archives/` with `archived`, `archived-from`, and `archive-reason` metadata (or clear archive fields and record history when reactivating). | [`references/guide-lifecycle.md`](references/guide-lifecycle.md)<br>[`references/guide-navigation.md`](references/guide-navigation.md)<br>[`references/guide-frontmatter-schemas.md`](references/guide-frontmatter-schemas.md) |
| **Audit or repair indexes, links, MOCs** | [`references/workflow-navigate.md`](references/workflow-navigate.md) | Reconcile collection registers (`00-*-index.md`, `project-index.md`), repair broken wikilinks/markdown links, and preserve `<!-- ref: UUID -->` and `## Definition of Done` markers. | [`references/guide-navigation.md`](references/guide-navigation.md)<br>[`references/guide-folder-conventions.md`](references/guide-folder-conventions.md) |
| **Import email or calendar `Source Record` files** | [`references/workflow-import-records.md`](references/workflow-import-records.md) | Keep reachable external sources link-only when requested, or import `.eml`/`.ics` `Source Record` payloads bit-for-bit with companion Markdown metadata and `UID`/`SEQUENCE` rescheduling checks. | [`references/rule-source-records.md`](references/rule-source-records.md)<br>[`references/rule-classification.md`](references/rule-classification.md) |

---

## Core Guidelines & Invariants

1. **Four-Category Evaluation Order (`PARA Category`)**: Evaluate placement in strict order: **Projects** (`1-projects/`, active finite efforts) $\rightarrow$ **Areas** (`2-areas/`, ongoing responsibilities including canonical `2-areas/daily-plans/YYYY.MM.DD-daily-plan.md`) $\rightarrow$ **Resources** (`3-resources/`, reference topics) $\rightarrow$ **Archives** (`4-archives/`, inactive history).
2. **`daily-tasks` Work-Record Alignment (`RecordKind` & `state`)**: Projects (`project`), Milestones (`milestone`), Tasks (`task`), External Blockers (`blocker`), and Daily Plans (`daily-plan`) use `state` (`ProjectState`, `MilestoneState`, `TaskState`, `BlockerState`) and `## Definition of Done` checklists without requiring `document-maturity`. Never write retired `task-state`. Knowledge and resource notes (`2-areas/` non-plan notes, `3-resources/`) use `document-maturity`.
3. **Zero `.nyssa-ai/` Inside `vault_root`**: Never create `.nyssa-ai/` configuration, secrets, or runtime state inside `vault_root`; only `vault_root/.temp/` is permitted for disposable scratch.
4. **Native Evidence & Protected Canonical Revisions**: Never modify or inject YAML into native `Source Record` payloads (`.eml`, `.ics`). For substantive changes to `established` or `canonical: true` knowledge notes, draft a proposal and preserve durable historical snapshots before applying changes.
5. **Non-Destructive Movement**: Compose with `manage-file-operations` when moving or renaming items; verify destination content and link integrity before removing the working source.

---

## Verification

Before reporting completion of any PARA vault task:
- [ ] Confirm prose notes (`document-maturity`) and `daily-tasks` work records (`RecordKind` + `state`, never writing `task-state`) conform to [`references/guide-frontmatter-schemas.md`](references/guide-frontmatter-schemas.md).
- [ ] Confirm related collection indexes, `project-index.md` files, and MOCs have been updated with valid relative links and intact `<!-- ref: UUID -->` / `## Definition of Done` markers.
- [ ] Confirm original native `Source Record` files remain bit-for-bit identical and zero `.nyssa-ai/` directories exist inside `vault_root`.
- [ ] For lifecycle changes, verify `state` (`completed`, `cancelled`, `resolved`) and archive fields (`archived`, `archived-from`, `archive-reason`) are accurately recorded.
