# Workflow: Classify a Single File

> [!IMPORTANT] Scope Directive
> Answers placement questions ("where does this file belong?") by evaluating a single file against the active spanning-tree Vault Folder Schema without mutating files.

## Steps

1. **Inspect Signals & Score Candidates**:
   - Run `python3 "<skill-dir>/scripts/triage_files.py" explain <file_path> --vault-root <vault_root>`.
2. **Report Recommendation & Rationale**:
   - State the top candidate node, matched signals (`filing-hint`, `contentSignals`, `purpose`, extension, or glossary terms), proposed lowercase `kebab-case` filename, and whether a new folder would be created.
   - Ask whether the user wants to apply the move now (`apply`) or hold the file in `roles.inbox`.

## Verification

- [ ] No files were created, modified, or moved during placement explanation.
- [ ] Recommendation cites the active schema preset (`para`, `standard`, or `custom`) and matched node signals.
