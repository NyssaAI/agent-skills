---
id: F-09.02
group: "09"
status: completed
---

# F-09.02 Project Per-Plugin Hook Toggles Across Hosts with Lockfile Parity

## Summary

Preview, apply, and roll back configured per-plugin and per-hook lifecycle toggles non-destructively across Antigravity, Claude Code, Codex, Cursor, and Hermes while refreshing `lock.json` SHA-256 host digests.

## User Need

Toggling a hook off or changing its target hosts must update native host hook manifests (`hooks.json`, `~/.claude/settings.json`, `~/.cursor/hooks.json`, `~/.codex/config.toml`, and Hermes bridges) without deleting user-authored hooks or triggering false `DRIFT` alarms in `apm.py verify`.

## Conceptual Context

- [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md): Projects attributed per-plugin hooks across coding hosts with rollback snapshots and SHA-256 lockfile digest synchronization.

## Scope

- Implement `preview_hook_projections`, `apply_hook_projections`, and `rollback_hook_projections` in `src/package_manager/hook_projector.py`.
- Rebuild Antigravity `<plugin_dir>/hooks.json` without unsupported `SessionEnd` entries, merge attributed `_apm_package` and `_apm_hook_id` hook entries into Claude Code and Cursor JSON configs, update `# apm-hooks:begin`..`# apm-hooks:end` blocks in Codex `config.toml`, and write Hermes `hooks-bridge.json` descriptors.
- Save pre-write backup snapshots in `~/.nyssa-ai/agent-skills/runtime/backups/hooks/<op-id>/` and refresh `lock.json` `host_digests` on apply and rollback.

## Out of Scope

- Modifying unrelated user-authored hooks, MCP server definitions, or model preferences in host configuration files.

## Inputs

- Layered hook toggles from `build_hooks_viewmodel`, canonical package store snapshots, and target host list.

## Outputs

- Dry-run unified diffs, updated host hook configuration files, timestamped rollback backup manifests, and synchronized `lock.json` SHA-256 digests.

## Acceptance

- Disabling or re-enabling a plugin or individual hook updates only attributed entries on selected hosts while preserving 100% of user-authored hooks byte-for-byte.
- Antigravity `hooks.json` projections omit `SessionEnd` and refresh `lock.json` `host_digests` so `verify_packages` reports zero drift (`passed: true`).
- `rollback_hook_projections` restores exact prior host files from `runtime/backups/hooks/<op-id>/` and re-synchronizes `lock.json` digests.

## Dependencies

- `F-01.02`
- `F-09.01`
