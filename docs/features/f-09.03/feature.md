---
id: F-09.03
group: "09"
status: completed
---

# F-09.03 Operate Per-Plugin Hooks via Top-Level Web Tab and CLI

## Summary

Expose a dedicated top-level **Hooks** tab (`/#hooks`) in the Local Web Console, a per-plugin **Hooks** section in the interactive Chat UI, and headless `apm.py hooks` `--json` subcommands with 1-to-1 parity.

## User Need

Developers and agents need fast, transparent control over lifecycle hooks from the browser, in chat on headless Linux machines, or through deterministic CLI automation without hand-editing JSON or TOML files across five coding hosts.

## Conceptual Context

- [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../../concepts/c-01-three-scope-configuration-and-storage-boundaries.md): Extends the CSRF-guarded loopback Web Console, Chat UI, and `--json` CLI with a top-level per-plugin Hooks surface.
- [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md): Operates per-plugin hook projections, diff modals, and rollbacks interactively and headlessly.

## Scope

- Add the top-level **Hooks** tab (`data-tab="hooks"`, `#panel-hooks`) to `src/setup_doctor/web_script.py`, `src/setup_doctor/web_hooks_js.py`, and `src/setup_doctor/web_client_js.py`, backed by CSRF-protected `/api/hooks/toggle`, `/api/hooks/diff`, `/api/hooks/apply`, and `/api/hooks/rollback` routes in `src/setup_doctor/web_hooks_api.py` and `src/setup_doctor/web_server.py`.
- Include `"hooks"` in `/api/state` and `build_chat_ui_snapshot`, rendering per-plugin hook status and quick actions in `src/setup_doctor/chat_renderer.py`.
- Add `apm.py hooks list|enable|disable|diff|apply|rollback` in `src/package_manager/apm_tui.py` and `src/package_manager/hook_projector.py`, and document usage in `skills/agent-package-manager/SKILL.md`.

## Out of Scope

- Exposing unauthenticated or non-loopback HTTP endpoints.

## Inputs

- Browser interactions on `http://127.0.0.1:<port>/#hooks`, `apm.py chat` invocations, or `apm.py hooks <action>` CLI arguments.

## Outputs

- Interactive per-plugin hook cards with master toggles, per-hook switches, per-host checkboxes, unified diff modal previews, rollback buttons, Chat UI Markdown summaries, and `--json` CLI responses.

## Acceptance

- `GET /api/state` and `apm.py hooks list --json` return identical per-plugin hook view-models, and `POST /api/hooks/*` rejects requests missing a valid `X-Nyssa-Token` CSRF header with HTTP `403`.
- Navigating to `/#hooks` renders per-plugin master switches, individual hook switches, per-host target checkboxes, official telemetry conflict badges, dry-run diff previews, and one-click rollback.
- `apm.py chat` renders the `### 2. Hooks` summary grouped by plugin alongside actionable CLI examples.

## Dependencies

- `F-00.04`
- `F-09.01`
- `F-09.02`
