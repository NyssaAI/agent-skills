---
name: agent-package-manager
description: >-
  **ORCHESTRATOR SKILL**: Install, update, pin, verify, remove, scaffold, and publish cross-host agent skill and plugin packages (`APM`) across Antigravity, Claude Code, Codex, Cursor, OpenClaw, and Hermes, toggle individual skills on or off, and run Guided Setup and Unified Doctor via the Chat UI or Local Web Console.
  USE FOR: "install agent package", "update installed skills across hosts", "enable or disable a skill", "toggle plugin skills", "configure skills in chat", "pin plugin version", "check host package drift", "run plugin setup wizard", "run agent-skills doctor", "scaffold new agent package", "publish package to catalog".
  INVOKES: references/workflow-*.md, scripts/apm.py.
  DO NOT USE FOR: Python/npm/pip OS library installation, general file moves (`manage-file-operations`), PARA vault organization (`manage-vault`), writing style drafting (`write-like-me`), or telemetry store backfill (`agent-telemetry`).
---

# Agent Package Manager (`APM`) & Unified Setup / Doctor

> [!IMPORTANT] Scope Directive
> Cross-host **Agent Package Manager (`APM`)**, interactive **Chat UI** (`apm.py chat`, default on Linux), and 4-tab Local Loopback Web Console (`http://127.0.0.1:<port>`) orchestrating SHA-256 lockfile-verified package installation (including `--skill <name>` single-skill extraction from multi-skill repos), non-destructive host configuration merges, `Tab 1` (`Skills` zero-token toggles), `Tab 2` (`Home & Doctor`), `Tab 3` (`Guided Setup`), `Tab 4` (`Telemetry & Stores`), and catalog publishing via [apm.py](scripts/apm.py). Does NOT own application OS package managers (`pip`, `npm`, `cargo`), general file transfers (`manage-file-operations`), PARA vaults (`manage-vault`), or telemetry transcript backfill (`agent-telemetry`).

## Triage

- **Configure setup, toggle skills, or run doctor (Chat UI + Web UI; Linux defaults to Chat UI)**: [workflow-chat-ui.md](references/workflow-chat-ui.md): run `python "<skill-dir>/scripts/apm.py" chat --json` first; on **Linux**, default directly to the interactive **Chat UI** in conversation and offer the **Web UI** (`apm.py web`) as an option; on Windows/macOS, offer both the **Web UI** and **Chat UI**.
- **Install, update, pin, verify, or roll back packages across coding hosts**: [workflow-install-and-sync.md](references/workflow-install-and-sync.md)
- **Headless Chat UI & CLI subcommands**: `apm.py chat [--json]`, `apm.py web`, `apm.py skills list|enable|disable <name> --json`, `apm.py setup [--vault-root <dir>] [--voice-scope global|baseline] [--hosts ...] [--apply] --json`, and `apm.py doctor [--repair <host|all>] --json`
- **Scaffold, hygiene-check, pack, or publish an agent package**: [workflow-publish-package.md](references/workflow-publish-package.md)

## Invariants

1. **Three-Scope Storage (`Global`, `Project`, `Vault`)**: Global installs lock in `~/.nyssa-ai/packages/lock.json` (`user_home`); Project installs lock in `<workspace>/.nyssa-ai/packages/lock.json`. Never install packages or `.nyssa-ai/` files inside a PARA `Vault` (`vault_root`) or self-load inside a package's own `repo_root`.
2. **Non-Destructive Host Merges**: Tag every merged hook or MCP entry by package ID and snapshot prior host files under Global `~/.nyssa-ai/agent-skills/runtime/backups/` before writing so user-authored `settings.json` and `config.toml` entries survive untouched.
3. **Cryptographic Integrity & Pins**: Verify SHA-256 digests before activation and honor `--pin` locks during `update`.

## Examples

- **Install & pin**: `python "<skill-dir>/scripts/apm.py" install github:NyssaAI/product-factory@v1.2.0 --pin --json`
- **Install one skill from a multi-skill repo**: `python "<skill-dir>/scripts/apm.py" install langfuse/skills --skill langfuse --json`
- **Doctor check & repair**: `python "<skill-dir>/scripts/apm.py" doctor --repair codex --json`

## Troubleshooting

- **Tamper / drift detected**: Run `scripts/apm.py verify --json` to inspect drifted host SHA-256 digests, then re-sync or run `rollback --op-id <id>`.
- **Pinned update skipped**: Unpin explicitly via `scripts/apm.py unpin <name> --json` before running `update`.

## Verification

- [ ] Lockfile (`lock.json`) records verified SHA-256 digests across all selected target hosts (`scripts/apm.py verify --json` exits `0`).
- [ ] Existing user-authored hooks, TOML blocks, and MCP server entries remain intact with a recorded rollback backup directory.
- [ ] Zero `.nyssa-ai/` or package directories were written inside `vault_root` or self-loaded into `repo_root`.
