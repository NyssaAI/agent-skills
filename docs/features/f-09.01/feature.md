---
id: F-09.01
group: "09"
status: completed
---

# F-09.01 Discover Plugin Lifecycle Hooks and Persist Per-Plugin Toggles

## Summary

Auto-discover lifecycle hooks (`PreToolUse`, `SessionStart`, `Stop`, `SessionEnd`) across installed `Agent Package Manager (APM)` packages and host plugin folders, detect conflicting official host telemetry integrations, and persist layered per-plugin and per-hook toggles across `Global Scope` and `Project Scope`.

## User Need

Users running multiple plugins such as `agent-skills` and `product-factory` across several coding hosts need one place to see which lifecycle hooks each plugin ships, toggle an entire plugin's hooks or individual hooks per host, and avoid duplicate trace exports when an official host telemetry integration is already active.

## Conceptual Context

- [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md): Discovers package lifecycle hooks from the canonical store and persists layered per-plugin and per-hook configuration.
- [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md): Detects official host telemetry integrations so `agent-telemetry` avoids double-exporting traces.

## Scope

- Implement `src/package_manager/hook_discovery.py` to scan canonical `~/.nyssa-ai/packages/store/` snapshots and installed host plugin directories, parse `hooks.json` and `hooks/hooks.json`, assign stable `<plugin>:<slug>` identifiers (such as `product-factory:safety-guard`, `product-factory:skill-contract`, `agent-skills:session-start`, and `agent-skills:telemetry-exporter`), and detect active official telemetry hooks on Claude Code and Codex.
- Implement `src/package_manager/hook_toggles.py` to read and write layered `hooks.plugins.<plugin>.enabled` and `hooks.items.<hook_id>.{enabled, hosts}` settings across `Global Scope` (`~/.nyssa-ai/agent-skills/config.json`) and `Project Scope` (`<repo_root>/.nyssa-ai/agent-skills/config.json`) while refusing writes inside `Vault Scope` (`vault_root`).

## Out of Scope

- Writing `.nyssa-ai/` hook configuration inside `vault_root` or mutating read-only `plugin_root` source trees.

## Inputs

- Installed `APM` packages, host plugin directories, host settings files (`~/.claude/settings.json`, `~/.codex/config.toml`), and Global or Project `config.json`.

## Outputs

- Grouped per-plugin `HookDescriptor` inventories, official telemetry conflict maps, and persisted `hooks` toggle blocks in `config.json`.

## Acceptance

- `discover_plugin_hooks` groups discovered hooks by owning plugin (`agent-skills`, `product-factory`, and any installed third-party packages) with deterministic `<plugin>:<slug>` IDs and lifecycle event lists.
- Active Claude Code `langfuse-observability` or native Codex `[otel]` configurations are surfaced in `official_telemetry_conflicts` and excluded from default `telemetry-exporter` host targets so traces are not double-exported.
- `set_hook_toggle` persists per-plugin master switches, per-hook switches, and per-host target lists in `Global Scope` or `Project Scope` while rejecting `Vault Scope` paths.

## Dependencies

- `F-00.01`
- `F-01.01`
- `F-06.04`
