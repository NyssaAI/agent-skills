---
name: agent-package-manager
description: >-
  **ORCHESTRATOR SKILL**: Install, update, pin, verify, remove, scaffold, and publish cross-host agent skill and plugin packages (`APM`) across Antigravity, Claude Code, Codex, Cursor, OpenClaw, and Hermes, plus launch the Local Web Console for Guided Setup and Unified Doctor.
  USE FOR: "install agent package", "update installed skills across hosts", "pin plugin version", "check host package drift", "run plugin setup wizard", "run agent-skills doctor", "scaffold new agent package", "publish package to catalog".
  INVOKES: references/workflow-*.md, scripts/apm.py.
  DO NOT USE FOR: Python/npm/pip OS library installation, general file moves (`manage-file-operations`), PARA vault organization (`para-vault`), writing style drafting (`write-like-me`), or telemetry store backfill (`agent-telemetry`).
---

# Agent Package Manager (`APM`) & Unified Setup / Doctor

> [!IMPORTANT] Scope Directive
> Cross-host **Agent Package Manager (`APM`)** and 3-tab Local Loopback Web Console (`http://127.0.0.1:<port>`) orchestrating SHA-256 lockfile-verified package installation (including `--skill <name>` single-skill extraction from multi-skill repos), non-destructive host configuration merges, `Tab 1` (`Home & Doctor`), `Tab 2` (`Guided Setup`), `Tab 3` (`Telemetry & Stores`), and catalog publishing via [apm.py](scripts/apm.py). Does NOT own application OS package managers (`pip`, `npm`, `cargo`), general file transfers (`manage-file-operations`), PARA vaults (`para-vault`), or telemetry transcript backfill (`agent-telemetry`).

## Triage

- **Install, update, pin, verify, remove, or roll back packages across coding hosts**: [workflow-install-and-sync.md](references/workflow-install-and-sync.md)
- **Open the 3-tab Local Web Console (`Home & Doctor`, `Guided Setup`, `Telemetry & Stores`) or run headless diagnostics**: invoke `python "<skill-dir>/scripts/apm.py" web` (or `doctor --json` / `setup --json` / `list --json` for headless agent JSON)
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
