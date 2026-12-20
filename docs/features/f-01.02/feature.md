---
id: F-01.02
group: "01"
status: completed
---

# F-01.02 Merge Host Hooks and Configs Non-Destructively with Rollback Backups

## Summary

Project and merge package skills, `always_on` rules, lifecycle hooks, and MCP server entries into host JSON, TOML, and YAML configurations while preserving unrelated user entries and recording `.temp/` rollback backups.

## User Need

Installing or removing an agent package must never wipe out a user's existing Claude Code hooks, Codex `config.toml` settings, Cursor MCP servers, or Antigravity plugins; every host config merge needs package-scoped ownership tracking, dry-run diffs, and instant rollback.

## Conceptual Context

- [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md): Merges and rolls back host hooks, `always_on` rules, and MCP server entries with `.temp/` backups and diff previews.

## Use Cases

None yet.

## Scope

- Implement non-destructive host configuration adapters in `src/package_manager/` projecting package `skills/`, `rules/`, `hooks/`, and MCP server definitions into:
  - Google Antigravity (`plugin.json`, `hooks.json`, `rules/`)
  - Claude Code (`.claude-plugin/plugin.json`, `~/.claude/settings.json` `hooks` and `mcpServers`)
  - OpenAI Codex (`.codex-plugin/plugin.json`, `~/.codex/config.toml` entries and hooks)
  - Cursor and Grok Bot (`.cursor-plugin/plugin.json`, `.cursor/hooks.json`, `.cursor/mcp.json`)
  - OpenClaw (`~/.openclaw/plugins/`)
  - Hermes Agent (`plugin.yaml` and `__init__.py` registration)
- Attribute every merged hook and MCP entry to its owning package ID in `lock.json` so `apm remove` or `apm sync` prunes only entries owned by that package while leaving user-authored hooks and MCP servers byte-intact.
- Save timestamped backups under `<active_root>/.temp/apm/backups/<op-id>/` before any host file edit and provide `apm diff` (unified diff preview) and `apm rollback --op-id <id>`.

## Out of Scope

- Modifying host operating-system PATH, firewall rules, or system-wide binaries outside user/workspace host directories.

## Inputs

- Resolved package bundle, target host set, active `lock.json`, and `--dry-run` or `--op-id` flags.

## Outputs

- Merged host configuration files, `.temp/apm/backups/<op-id>/` snapshot manifest, and unified diff report.

## Acceptance

- Merging a package's hooks and MCP entries into a `~/.claude/settings.json` or `~/.codex/config.toml` that already contains custom user hooks and MCP servers preserves 100% of user entries on both `install` and subsequent `remove`.
- Running `apm rollback --op-id <id>` restores every modified host configuration file to its exact pre-operation SHA-256 digest.

## Dependencies

- `F-00.01`
- `F-01.01`
