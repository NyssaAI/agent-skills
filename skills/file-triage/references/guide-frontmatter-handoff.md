# Guide: Frontmatter & Peer Skill Handoffs

> [!IMPORTANT] Scope Directive
> Explains how `file-triage` handles Markdown frontmatter fields during filing and hands off follow-on work to `manage-file-operations`, `manage-vault`, `daily-tasks`, and `write-like-me`.

When filing a Markdown note, `file-triage` folds inbox-only intent keys (`filing-hint`, `filing-destination`, `context`) into a `## Capture Context` section in the note body before removing those keys from YAML frontmatter. Filing alone never promotes `document-maturity` or `canonical` authority, and `daily-tasks` `RecordKind` work records (`project`, `milestone`, `task`, `blocker`, `daily-plan`) keep `state` intact (never writing retired `task-state`). After hash-verified moves (`manage-file-operations`), `file-triage` invokes `manage-vault` MOC synchronization so owning L0/L1 indexes reflect newly filed notes.
