---
id: F-00.03
group: "00"
status: completed
---

# F-00.03 Diagnose Installed harness-adapter Health Across Target Hosts

## Summary

Inspect target host installations, `SessionStart` hook trust, and three-scope storage boundaries across supported AI coding platforms with actionable repair guidance.

## User Need

Users and agents need a fast headless diagnostic engine to confirm which coding hosts see the current plugin version, whether startup hooks are active, and whether any workspace has misplaced plugin files.

## Conceptual Context

- [C-02: Multi-platform harness-adapter Packaging & Host Smoke Verification](../../concepts/c-02-multi-host-harness-adapter-packaging.md): Checks installed host registrations, `SessionStart` hook trust, and three-scope isolation outside `repo_root`.

## Use Cases

None yet.

## Scope

- Inspect installed `agent-skills` registrations across user-level and target-workspace host directories (Antigravity, Claude Code including `installed_plugins.json` and `cache/<mkt>/<pkg>/<ver>`, Codex including `local/` and `cache/<mkt>/<pkg>/<ver>`, OpenClaw, Hermes Agent, and Cursor).
- Compare installed manifest versions and hook entrypoints against the active `plugin.json` version and staged `.temp/dist/` outputs.
- Distinguish hosts supporting automatic `SessionStart` foundation delivery from static-package hosts (`on_demand_foundation`) so runtime capabilities are never overstated.
- Detect accidental self-loaded `.agents/` or `.hermes/` folders inside `repo_root` or `.nyssa-ai/` files inside a configured `vault_root`, emitting concrete remediation commands.

## Out of Scope

- Interactive full-screen Terminal UI wizard and dashboard rendering (covered by `F-00.04`).
- Running isolated headless host CLI smoke probes (covered by `F-07.02`).

## Inputs

- `user_home`, optional target workspace or `vault_root` paths, and staged `.temp/dist/` metadata.

## Outputs

- Structured JSON and human-readable health report listing each detected host, installed version, hook delivery state, three-scope hygiene status, and exact repair steps.

## Acceptance

- Missing, outdated, or untrusted `SessionStart` hook registrations are flagged per host with zero false passes.
- Hosts lacking `SessionStart` support are reported accurately as `on_demand_foundation` rather than failing or claiming startup hook execution.
- Any `.nyssa-ai/` presence inside `vault_root` or self-loaded `.agents/` or `.hermes/` directory inside `repo_root` produces an explicit error finding and fix command.

## Dependencies

- `F-00.01`
- `F-00.02`
