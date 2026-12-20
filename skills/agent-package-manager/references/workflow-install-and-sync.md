# Workflow: Install, Sync, and Diagnose Multi-Host Packages

> [!IMPORTANT] Scope Directive
> Governs installing, updating, pinning, verifying, removing, and rolling back agent packages across Antigravity, Claude Code, Codex, Cursor, OpenClaw, and Hermes, plus running `doctor` and `setup` diagnostics. Does NOT own authoring or publishing new package releases (see [workflow-publish-package.md](workflow-publish-package.md)).

## Procedure

1. **Inspect Current Health (`doctor` / `list`)**:
   - Run `python "<skill-dir>/scripts/apm.py" doctor --json` (or omit `--json` to open `Tab 1: Unified Doctor` in the local browser Web Console).
   - Run `python "<skill-dir>/scripts/apm.py" list --json` to inspect installed versions, pin locks, and per-host drift badges.
2. **Choose Scope (`Global` vs `Project`)**:
   - Default to **Global** (`~/.nyssa-ai/packages/lock.json`) for personal coding tools.
   - Pass `--workspace <repo_path>` for **Project**-scoped installs; verify the target is not a PARA `Vault` (`vault_root`) or the package's own source `repo_root`.
3. **Execute Lifecycle Action**:
   - **Install**: `python "<skill-dir>/scripts/apm.py" install <name|org/repo|github:org/repo@tag|local-path> [--skill <subskill>] [--pin] [--catalog <catalog.json>] --json`
   - **Update**: `python "<skill-dir>/scripts/apm.py" update <package-name> [--catalog <catalog.json>] --json` (skips pinned packages safely).
   - **Pin / Unpin**: `python "<skill-dir>/scripts/apm.py" pin <package-name> --json` or `unpin <package-name> --json`.
   - **Remove / Rollback**: `python "<skill-dir>/scripts/apm.py" remove <package-name> --json` or `rollback --op-id <op-id> --json`.
4. **Verify Integrity**:
   - Run `python "<skill-dir>/scripts/apm.py" verify --json` to confirm every installed host directory matches its locked SHA-256 tree digest.

## Verification

- [ ] `scripts/apm.py verify --json` reports `"passed": true` with zero host SHA-256 drift.
- [ ] Pre-existing user hooks and MCP servers in `~/.claude/settings.json` and `~/.codex/config.toml` remain intact.
- [ ] Rollback backup directory exists under `~/.nyssa-ai/agent-skills/runtime/backups/`.
