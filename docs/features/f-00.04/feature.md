---
id: F-00.04
group: "00"
status: completed
---

# F-00.04 Run Interactive Plugin Setup Wizard and Unified Doctor Web Console

## Summary

Provide a zero-dependency local loopback Web Console (`127.0.0.1`) serving `Tab 1: Unified Doctor Dashboard` and `Tab 2: Guided Setup Wizard` with live dry-run diff modals, CSRF protection, and matching `--json` commands to configure Global/Project/Vault scopes, voice profiles, hosts, and telemetry.

## User Need

Human builders onboarding or troubleshooting `agent-skills` across multiple coding hosts need an approachable browser interface showing overall health at a glance and guiding setup with exact diff previews and masked password inputs before modifying disk state, while agents need `--json` parity.

## Conceptual Context

- [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../../concepts/c-01-three-scope-configuration-and-storage-boundaries.md): Serves Tab 1 (`Unified Doctor Dashboard`) and Tab 2 (`Guided Setup Wizard`) in a local loopback browser app alongside headless `--json` setup and repair commands.
- [C-02: Multi-platform harness-adapter Packaging & Host Smoke Verification](../../concepts/c-02-multi-host-harness-adapter-packaging.md): Surfaces live multi-host drift diagnostics and one-click repairs in the Unified Doctor Web Console.
- [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md): Embeds live `APM` host drift status and links directly into Tab 3 (`APM Packages`).

## Use Cases

- [UC-00.04.01: Inspect Health and Repair Drift in Unified Doctor Web Console](uc-00.04.01-inspect-and-repair-via-doctor-dashboard.md)
- [UC-00.04.02: Complete First-Run Guided Setup Wizard in Local Web Console](uc-00.04.02-complete-first-run-setup-wizard.md)

## Scope

- Implement the zero-dependency Python loopback HTTP server (`src/setup_doctor/web_server.py` and `src/setup_doctor/web_assets.py`) bound exclusively to `127.0.0.1:<ephemeral-port>`, auto-opening the user's browser (`webbrowser.open`), protected by an ephemeral per-launch `X-Nyssa-Token` CSRF header, and grounded in [DESIGN.md](../../design/DESIGN.md) CSS tokens.
- **Tab 1 (`Unified Doctor Dashboard`)**: Aggregate three-scope boundary checks (`Global`, `Project`, `Vault` + read-only install guard in `F-00.01`), installed host matrix and drift (`F-00.03` / `APM`), `vault_root` structure and pending `0-inbox/` item count (`manage-vault`), active `Writing Voice Profile` scope (`write-like-me`), and configured `Langfuse` / `PostHog` sink health (`agent-telemetry`), supporting dry-run diff modal inspection and targeted or batch repair with backups.
- **Tab 2 (`Guided Setup Wizard`)**: Guide users across Global/Project scope selection, `Vault` (`vault_root`) path configuration, `Writing Voice Profile` scaffolding, target host checkboxes, and optional telemetry store setup with a live dry-run diff preview before applying.

## Out of Scope

- Publicly exposed network bindings (`0.0.0.0`) or external npm/Node runtime dependencies.

## Inputs

- Loopback HTTP requests (`GET /`, `GET /api/state`, `POST /api/*` with `X-Nyssa-Token`), `user_home`, optional `repo_root` and `vault_root`, or headless `--json` / `--apply` CLI flags.

## Outputs

- Served local HTML5/CSS/JS Web Console (`http://127.0.0.1:<port>`) or structured `--json` view-model output, `runtime/backups/` rollback snapshots, and applied configuration/host updates upon explicit confirmation.

## Acceptance

- Server binds strictly to `127.0.0.1`, serves all four navigation tabs (`Doctor`, `Setup Wizard`, `APM Packages`, `Telemetry & Stores`), and rejects any `POST /api/*` mutation lacking a valid `X-Nyssa-Token` with HTTP `403`.
- Previewing a repair or setup plan displays the exact unified diff and backup target without modifying files on disk until confirmed.
- Running `doctor --json` or `setup --json` returns the exact underlying view-model fields shown in the Web Console without starting a web server.

## Dependencies

- `F-00.01`
- `F-00.03`
- `F-04.03`
- `F-05.03`
