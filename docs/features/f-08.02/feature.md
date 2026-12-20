---
id: F-08.02
group: "08"
status: completed
---

# F-08.02 Delegate Upstream Langfuse Skill Installation and Prune Duplicate Projections

## Summary

Delegate companion skill installation to upstream `npx skills add langfuse/skills` (preserving both `langfuse` and `migrate-to-langfuse`), honor MCP Bundled Skills on supporting hosts, retain full-package `APM` projection strictly as an offline fallback, and prune duplicate host copies.

## User Need

Installing `github:langfuse/skills` with a hardcoded `subskill="langfuse"` filter dropped `migrate-to-langfuse` and created duplicate `langfuse` skill prompt injections whenever `~/.agents/skills/langfuse` or MCP Bundled Skills (`io.modelcontextprotocol/skills`) was already active.

## Conceptual Context

- [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md): Delegates `langfuse` and `migrate-to-langfuse` installation to upstream `npx skills add langfuse/skills` and MCP Bundled Skills while pruning duplicate `APM` host projections.

## Scope

- Build multi-channel Langfuse skill detector and installer (`src/telemetry/langfuse_companion.py`) inspecting `~/.agents/skills/`, `<repo_root>/.agents/skills/`, MCP Bundled Skills on wired MCP-Skills hosts, and `APM` host plugin directories.
- Delegate installation to `npx --yes skills add langfuse/skills` when `npx` is available, falling back to full-repository `APM` installation (including both `langfuse` and `migrate-to-langfuse`) only when `npx` is absent.
- Detect and prune redundant `APM` `langfuse` host directories (after snapshotting backups under `runtime/backups/`) when `~/.agents/skills/langfuse` or MCP Bundled Skills already supplies the official skills, surfacing duplicate warnings and repair guidance in `apm.py doctor`.
- Sharpen `skills/agent-telemetry/SKILL.md` routing boundaries and post-setup handoff prompts so SDK instrumentation, trace querying, prompt management, datasets, evaluations, error analysis, Topics, dashboards, and vendor migrations route directly to official `langfuse` and `migrate-to-langfuse`.

## Out of Scope

- Forking or rewriting upstream `langfuse` or `migrate-to-langfuse` skill instructions.

## Inputs

- User host environment (`~/.agents/skills/`, host plugin folders, `lock.json`, `npx` availability) and install/dedupe commands via Web Console, Chat UI, or CLI.

## Outputs

- Deduplicated active `langfuse` and `migrate-to-langfuse` availability report, backed-up removal of redundant `APM` copies, and explicit skill routing handoffs.

## Acceptance

- Channel inspection accurately detects `~/.agents/skills/langfuse`, `~/.agents/skills/migrate-to-langfuse`, MCP Bundled Skills availability, and `APM` projections, flagging duplicate active copies across the same host.
- Installing via Web Console or CLI runs upstream `npx --yes skills add langfuse/skills` when `npx` is available (or installs the untruncated `github:langfuse/skills` package containing both `langfuse` and `migrate-to-langfuse` on fallback) and prunes duplicate `APM` projections cleanly with rollback backups.

## Dependencies

- `F-01.01`
- `F-06.05`
- `F-08.01`
