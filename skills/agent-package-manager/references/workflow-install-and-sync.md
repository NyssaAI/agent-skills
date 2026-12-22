# Workflow: Install, Sync, and Diagnose Multi-Host Packages

> [!IMPORTANT] Scope Directive
> Governs installing, updating, pinning, verifying, removing, and rolling back agent packages via bundled `scripts/apm.py` (`lock.json`) across Antigravity, Claude Code, Codex, Cursor, OpenClaw, and Hermes, plus running `doctor` and `setup` diagnostics. When a host or repository manages dependencies via Microsoft `apm` CLI (`~/.apm/apm.yml` or `<repo_root>/apm.yml`), follow [workflow-microsoft-apm.md](workflow-microsoft-apm.md) instead. Does NOT own authoring or publishing new package releases (see [workflow-publish-package.md](workflow-publish-package.md)).

## Procedure

1. **Select Chat UI vs. Web UI (Linux Defaults to Chat UI)**:
   - Follow [workflow-chat-ui.md](workflow-chat-ui.md): on **Linux**, default to the interactive **Chat UI** (`python "<skill-dir>/scripts/apm.py" chat`) and explicitly offer the **Web UI** (`apm.py web`) if the user prefers the browser; on Windows and macOS, offer both the **Web UI** and **Chat UI** unless the user already named one.
2. **Inspect Current Health & Active Skills (`doctor` / `skills` / `list`)**:
   - In chat mode, run `python "<skill-dir>/scripts/apm.py" doctor --json`, `skills list --json`, or `list --json` to inspect scopes, active skills, startup token budgets, and per-host drift.
   - To toggle individual skills on or off (pruning disabled skills to 0 startup tokens across hosts), run `python "<skill-dir>/scripts/apm.py" skills disable <skill-name> --json` or `skills enable <skill-name> --json`.
   - To run Guided Setup in chat, preview with `python "<skill-dir>/scripts/apm.py" setup --vault-root <path> --voice-scope global --hosts antigravity claude-code codex cursor --json`, confirm with the user, and execute with `--apply --json`.
3. **Choose Scope (`Global` vs `Project`)**:
   - Default to **Global** (`~/.nyssa-ai/packages/lock.json`) for personal coding tools.
   - Pass `--workspace <repo_path>` for **Project**-scoped installs; verify the target is not a PARA `Vault` (`vault_root`) or the package's own source `repo_root`.
4. **Execute Package Lifecycle Action**:
   - **Install**: `python "<skill-dir>/scripts/apm.py" install <name|org/repo|github:org/repo@tag|local-path> [--skill <subskill>] [--pin] [--catalog <catalog.json>] --json`
   - **Update**: `python "<skill-dir>/scripts/apm.py" update <package-name> [--catalog <catalog.json>] --json` (skips pinned packages safely).
   - **Pin / Unpin**: `python "<skill-dir>/scripts/apm.py" pin <package-name> --json` or `unpin <package-name> --json`.
   - **Remove / Rollback**: `python "<skill-dir>/scripts/apm.py" remove <package-name> --json` or `rollback --op-id <op-id> --json`.
5. **Verify Integrity**:
   - Run `python "<skill-dir>/scripts/apm.py" verify --json` to confirm every installed host directory matches its locked SHA-256 tree digest.

## Verification

- [ ] `scripts/apm.py verify --json` reports `"passed": true` with zero host SHA-256 drift.
- [ ] Pre-existing user hooks and MCP servers in `~/.claude/settings.json` and `~/.codex/config.toml` remain intact.
- [ ] Rollback backup directory exists under `~/.nyssa-ai/agent-skills/runtime/backups/`.
