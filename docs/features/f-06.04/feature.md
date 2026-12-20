---
id: F-06.04
group: "06"
status: completed
---

# F-06.04 Configure Telemetry Hooks Across Supported AI Coding Hosts

## Summary

Install and merge lifecycle telemetry hooks (`SessionStart`, `PostToolUse`, `Stop`, `SessionEnd`) and native OTel settings non-destructively across Antigravity, Claude Code, Codex, Cursor, and Hermes with `.temp/` backups and dry-run diffs.

## User Need

Setting up telemetry hooks by hand across AGY, Claude Code, Codex, Cursor, and Hermes is error-prone because each host uses different config paths, event names, and native OTel environment or TOML formats; users need an automated, reversible hook configurator.

## Conceptual Context

- [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md): Non-destructively wires and backs up telemetry hooks and native OTel settings across AGY, Claude Code, Codex, Cursor, and Hermes.

## Use Cases

None yet.

## Scope

- Build a cross-host telemetry hook configurator (`src/telemetry/host_hooks.py`) supporting `inspect`, `diff`, `apply`, and `rollback` across:
  - **Google Antigravity (`AGY`)**: Workspace `.agents/plugins/.../hooks.json` and user-level `.gemini/config/` hook wiring.
  - **Claude Code**: `~/.claude/settings.json` (and workspace `.claude/settings.json`) `hooks` (`SessionStart`, `PostToolUse`, `Stop`, `SessionEnd`) plus optional native Claude Code `CLAUDE_CODE_ENABLE_TELEMETRY` / `OTEL_EXPORTER_OTLP_*` env wiring when requested.
  - **OpenAI Codex**: `~/.codex/config.toml` `[otel]` exporter blocks and Codex lifecycle `hooks.json` entries.
  - **Cursor**: `.cursor/hooks.json` post-tool and stop telemetry forwarders.
  - **Hermes Agent**: `.hermes/` plugin lifecycle telemetry bridge.
- Preserve 100% of existing user-authored hooks, permissions, and unrelated TOML/JSON keys on merge and removal, saving restorable snapshots under `.temp/telemetry/hook-backups/<op-id>/` before any write.

## Out of Scope

- Modifying unapproved hosts or writing plaintext API keys directly into tracked workspace `.claude/settings.json` or `.codex/` files (hooks resolve secrets dynamically from sealed `~/.nyssa-ai/` custody via `F-06.01`).

## Inputs

- Selected host list, scope (`user_home` global vs. target workspace), enabled `Telemetry Sink` profile, and `--dry-run` flag.

## Outputs

- Unified diff preview (`diff`), updated host hook configuration files with zero plaintext secrets (`apply`), and `.temp/telemetry/hook-backups/<op-id>/` rollback manifest.

## Acceptance

- Applying telemetry hooks to pre-populated `~/.claude/settings.json`, `~/.codex/config.toml`, Antigravity `hooks.json`, and `.cursor/hooks.json` fixtures preserves every pre-existing user hook and setting while adding the multi-store forwarder hooks.
- Zero plaintext Langfuse or PostHog keys are written into host hook JSON or TOML files.
- Rolling back `--op-id <id>` restores every modified host config file to its exact original SHA-256 digest.

## Dependencies

- `F-00.01`
- `F-01.02`
- `F-06.01`
- `F-06.03`
