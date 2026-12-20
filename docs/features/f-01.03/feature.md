---
id: F-01.03
group: "01"
status: completed
---

# F-01.03 Inspect and Operate Agent Packages via Local Matrix Web Console

## Summary

Deliver `Tab 3: APM Catalog & Host Matrix Web Console` (and `--json` agent parity) to search packages, inspect per-host component counts and drift, preview host-config merge diffs, and trigger installs, updates, pins, or rollbacks.

## User Need

When managing multiple packages across six coding hosts, users need a clear browser matrix showing which package versions and components (`Skills`, `Rules`, `Hooks`, `MCP`) are active on each host, where drift exists, and what a merge will change before clicking apply.

## Conceptual Context

- [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md): Delivers Tab 3 (`APM Catalog & Host Matrix Web Console`) and matching `--json` agent commands.

## Use Cases

- [UC-01.03.01: Browse, Install, Diff, and Roll Back Packages in APM Web Console](uc-01.03.01-operate-packages-in-apm-matrix-tui.md)

## Scope

- Implement **Tab 3 (`APM Packages`)** inside the local loopback Web Console per [DESIGN.md](../../design/DESIGN.md) (`/#apm` or `apm web`).
- Provide live client-side search across installed packages, plus an install bar accepting `github:owner/repo@tag`, catalog package names, or local folder paths with a pin checkbox.
- Render the **Packages & Lockfile Card** (`PINNED`, `LOCKED`, `UPDATE` pills) alongside the **Host Projection & Merge Inspector** (`AGY`, `Claude`, `Codex`, `Cursor`, `OpenClaw`, `Hermes` component counts + SHA-256 digest verification).
- Wire CSRF-protected API actions for `Install`, `Update`, `Pin/Unpin`, `Verify`, `Preview Diff`, `Rollback`, and `Remove`, all backed by identical `apm <cmd> --json` outputs.

## Out of Scope

- Paid billing or hosted SaaS marketplace web portals.

## Inputs

- `lock.json`, configured catalog index JSONs, host directory scans, and browser API requests or `--json` CLI inputs.

## Outputs

- Interactive `Tab 3` browser matrix (or `--json` matrix state) and executed `APM` lifecycle operations with rollback backup receipts.

## Acceptance

- Selecting any package in `Tab 3` displays exact per-host component counts (`Skills`, `Rules`, `Hooks`, `MCP`) and SHA-256 verification status matching `apm inspect --json`.
- Opening the merge diff modal previews attributed host config changes with zero disk mutations until confirmed.

## Dependencies

- `F-00.04`
- `F-01.01`
- `F-01.02`
