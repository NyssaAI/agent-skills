# Safe File Operations

> [!IMPORTANT] Scope Directive
> Defines identity verification, collision handling, interrupted-operation recovery, naming/date rules, and single-root `.temp/` scratch isolation across `repo_root`, `runtime_root`, and `vault_root`. Does NOT define PARA vault folder hierarchies (owned by `manage-vault/references/guide-folder-conventions.md`).

## Identity and collisions

Before a write or move, inspect the source and destination. Match a returning item by its reliable identifier (such as UUID `id`, `Message-ID`, `UID`, or `Source-ID`) or content and provenance; a matching name alone does not prove identity. Reuse an existing identical item instead of creating a duplicate. Preserve both items when identity or differences remain uncertain.

Never overwrite an unrelated item. For distinct items that need the same name, append `-2`, `-3`, and so on before the extension, using the first unused name. Apply the suffix to a folder name when folders collide. Keep an established item's name stable on later imports or revisions; a retry of the same operation is not a new collision.

## Interrupted operations

Before retrying a partially completed create, copy, move, or archive, inspect the source, intended destination, any preserved original or backup, and affected references. Compare content and provenance while allowing for edits that the operation intentionally made.

If the destination belongs to the same operation, reuse verified completed work and finish only the missing steps. For a move, rename, or archive, verify destination content and references before removing a remaining working source. For a copy or import, retain the source. If the source is already gone, finish missing references or metadata without recreating it. Do not reconstruct lost evidence by guessing.

If copies diverged beyond the intended changes or identity is uncertain, preserve both and resolve the difference before overwriting, merging, or removing either. Report unresolved recovery work instead of claiming completion.

## Naming and dates

Use lowercase kebab-case slugs for new names unless the destination has an established convention. Preserve existing names and file extensions unless a rename is part of the task.

For time-bound work or records, use `YYYY.MM.DD-descriptive-slug` as the file stem or folder name. The default date is when the document was produced or the folder was created. A `Project` folder in `vault_root/1-projects/` uses the project's creation date (`YYYY.MM.DD-<slug>/project-index.md`), a `Daily Plan` in `vault_root/2-areas/daily-plans/` uses the planned calendar date (`YYYY.MM.DD-daily-plan.md`), an executed contract uses its signing date, and a published report uses its publication date. Keep the prefix stable through later edits or target-date changes.

Preserve an existing document's original production date when copying, downloading, or importing it; those operations do not create a new document. A newly authored document uses its own creation date. Follow an explicit local date convention where one applies.

Use `descriptive-slug` for enduring, undated items. If an existing document's production date is unknown, preserve its name or use an undated name rather than inventing a date.

## Intermediate work

Each active root (`repo_root`, `runtime_root`, or `vault_root` — never read-only `plugin_root`) uses a single root `.temp/` directory for intermediate output and staged build bundles (`<repo_root>/.temp/dist/`). Create `.temp/` at that root when needed if it does not exist; do not create `artifacts/` or nested sub-unit `.temp/` trees. Keep scripts, exports, drafts, and other disposable work in a task-specific subdirectory such as `.temp/reconciliation-check/`.

Exclude `.temp/` from Git and applicable sync services through supported configuration accessible within the task's authorized root. When `repo_root` is the active root, use `/.temp/` in its `.gitignore`. When a Syncthing folder root (such as `vault_root`) is the active root, use `/.temp` in its root `.stignore` (without a trailing slash). Preserve existing rules and verify that rule ordering allows the exclusion to take effect. Ignore rules do not untrack files already in Git; report those separately without silently removing them from the index.

Syncthing does not sync `.stignore` itself; a verified local exclusion does not establish exclusion on other devices. Report unsupported or inaccessible sync settings and unverified devices. Do not expand ordinary file work into remote-device configuration or claim exclusions that were not verified.

Keep retained deliverables in their intended permanent locations. Verify a retained copy before removing its intermediate version. Clean up only disposable files created for the current task; preserve unrelated `.temp/` contents.
