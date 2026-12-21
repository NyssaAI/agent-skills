# Workflow: Batch Triage Inbox or External Drop Folder

> [!IMPORTANT] Scope Directive
> Runs batch classification, dry-run table preview, and hash-verified routing for unfiled items in `roles.inbox` or external drop directories (such as `~/Downloads`). Does NOT own vault schema setup or archiving (`manage-vault`) or known-path moves (`manage-file-operations`).

## Steps

1. **Resolve Schema & Preview Plan**:
   - Run `python3 "<skill-dir>/scripts/triage_files.py" plan <source_dir> --vault-root <vault_root>` (omit `<source_dir>` to default to `roles.inbox`).
   - Present the GFM Markdown dry-run table (`Source`, `Detected Kind & Signals`, `Proposed Destination`, `Confidence & Action`).
2. **Confirm Exceptions Before Mutating**:
   - Hold any item marked `hold-in-inbox`, `ask-user`, `collision-hold`, or `*-confirm-folder` until the user approves or clarifies.
   - Never route uncertain items into `roles.archives` and never create `inbox/archive/` shadow duplicates.
3. **Apply Non-Destructively**:
   - Execute `python3 "<skill-dir>/scripts/triage_files.py" apply <source_dir> --vault-root <vault_root>` (moves by default; pass `--copy` to retain external source files).
   - Confirm hash-verified `.temp/` rollback journal, folded inbox intent fields, preserved raw payloads, and refreshed destination MOCs.

## Verification

- [ ] Dry-run table shown before applying moves on ambiguous, colliding, or new-folder items.
- [ ] All applied destinations sit inside `vault_root` with zero `.nyssa-ai/` directories created inside `vault_root`.
- [ ] Destination MOCs updated and `validate_vault.py validate <vault_root>` passes.
