# Tech Stack

Record high-level technology context for planning. Keep this file descriptive.

## Stack Summary

`agent-skills` is a cross-host Hybrid Plugin implementing the `Sibling Facade Skills` architecture (`agent-package-manager`, `manage-vault`, `write-like-me`, and `agent-telemetry` alongside peer skill `manage-file-operations`). It pairs a `Scale A` stdlib-first Python capability suite (`src/<capability>/`) with a **Local Loopback Web Console (`http://127.0.0.1:<port>`)** for human operators and deterministic `--json` CLI subcommands for AI coding agents.

## Languages and Runtimes

- **Python (`3.12+`, stdlib-first)**: Powers `src/setup_doctor/`, `src/package_manager/`, `src/file_operations/`, `src/manage_vault/`, `src/writing_voice/`, `src/telemetry/`, `src/host_doctor/`, lifecycle `hooks/`, `scripts/assemble.py`, `scripts/validate.py`, and the local loopback `http.server` API across Windows, macOS, and Linux.
- **Local Web Console Layer (`HTML5 + CSS Tokens + Vanilla ES2022 JS`)**: Zero-dependency browser application served from `127.0.0.1:<ephemeral-port>` via `http.server.ThreadingHTTPServer` and opened with `webbrowser.open`, protected by an ephemeral per-launch `X-Nyssa-Token` CSRF header and backed by the exact same typed JSON view-models serialized by `--json` headless mode.
- **Markdown, YAML & TOML**: Defines progressive `SKILL.md` entrypoints, flat typed `references/*.md` modules, always-on `rules/*.md`, Waza trigger specs, and non-destructive JSON/TOML/YAML host configuration mergers (`~/.claude/settings.json`, `~/.codex/config.toml`, Antigravity `hooks.json`, `.cursor/hooks.json`, Hermes `plugin.yaml`).

## Frameworks and Services

- **Layered Configuration & Secret Custody (`NyssaAI.Configuration`)**: Resolves `.nyssa-ai/agent-skills/config.json` from `user_home` to `repo_root` and seals multi-store credentials (`Langfuse` Basic Auth keys, `PostHog` `phc_...` project keys, and custom `OTLP` headers) using FormatVersion 2 AES-256-GCM encryption under `~/.nyssa-ai/`.
- **Multi-Store Telemetry Fan-Out (`Langfuse`, `PostHog`, `OTLP/HTTP`)**:
  - **Langfuse Sink**: Exports OTLP/HTTP JSON trace spans (`/api/public/otel/v1/traces`) correlated by `session.id`, `langfuse.session.id`, and `turn_id` so users run trace and dataset evaluations inside Langfuse.
  - **PostHog Sink**: Exports PostHog Batch/Capture payloads (`/batch/` and `/i/v0/e/`) emitting feature-path steps (`$feature_interaction`, `skill_routed`, `workflow_completed` with `distinct_id`, `$session_id`, and path sequence properties for PostHog **User Paths** and **Funnels**) alongside `$ai_trace` / `$ai_span` observability events.
  - **Generic OTLP/HTTP Sink**: Supports additional standards-compliant OTLP trace receivers (Honeycomb, Arize Phoenix, Datadog, Grafana Tempo).
- **Agent Package Manager (`APM`) Lockfile & Registry Protocol**: Resolves packages from NyssaAI or custom JSON catalog indexes, GitHub repositories/tags (`owner/repo@vX.Y.Z` tarballs or git clones), and local directories, pinning exact versions and SHA-256 tree digests in `~/.nyssa-ai/packages/lock.json` (or `<workspace>/.nyssa-ai/packages/lock.json`).

## Storage and Artifacts

- **Global Scope (`user_home`, `~`)**: Stores `~/.nyssa-ai/config-manifest.json`, `~/.nyssa-ai/agent-skills/config.json`, encrypted telemetry sink credentials, global `APM` lockfiles (`~/.nyssa-ai/packages/lock.json`), personal `Writing Voice Profile` directories, default `runtime/` logs and `Trace Export Watermark` ledgers (`~/.nyssa-ai/agent-skills/runtime/`), and host user-config files (`~/.claude/`, `~/.codex/`, `~/.gemini/`, `~/.cursor/`, `~/.openclaw/`, `~/.hermes/`).
- **Project Scope (`repo_root`, optional)**: Tracks project or plugin source, `docs/` (including [docs/design/DESIGN.md](design/DESIGN.md)), `test/`, and `evals/`, optional project `.nyssa-ai/` overrides, plus one gitignored `.temp/` workspace for staged distributions (`.temp/dist/`), host-merge and file-operation rollback journals, voice backups, and evaluation sandboxes.
- **Vault Scope (`vault_root`, optional)**: Stores pure PARA Markdown content (`0-inbox/` through `4-archives/`, intact `4-archives/<project>/` bundles, flat archived notes and `Source Record` companions, and L0/L1 Area `Map of Content (MOC)` files) plus disposable `vault_root/.temp/` staging, with zero `.nyssa-ai/` files.
- **Internal Plumbing Guards (`plugin_root` & Persona `runtime/`)**: Installed `plugin_root` directories remain read-only at runtime across all host environments, and persona directories (`SOUL.md` + `IDENTITY.md`) isolate their own `runtime/` subfolder without polluting project code repos.

## Tooling

- **Design System & Web Console Verification**: `factory-design` (`design_cli.mjs consult` and `review-plan` against `docs/design/DESIGN.md`) and loopback HTTP integration tests verifying CSRF protection, zero secret leakage, and 1-to-1 `--json` parity across all four Web Console tabs.
- **Assembly, Spec & Structural Validation**: `scripts/assemble.py`, `scripts/validate.py`, `factory-spec` `validate_docs.mjs` and `spec_cli.py sequence`, `factory-standards` Python AST checks, `mypy --strict src`, and `pytest test/unit test/use_case`.

## Constraints and Unknowns

- **Zero Mandatory Third-Party Runtime Dependencies**: Core CLIs, hooks, and the local loopback Web Console server must run on stock Python 3.12+ and any modern system browser across Windows, macOS, and Linux without requiring Node.js, npm builds, or C extensions at runtime.
- **Licensing**: Distributed under the Apache License 2.0 (`LICENSE`).
