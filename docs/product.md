# Product

## Purpose

Foundational AI agent workflows break down when users must hand-edit six different host plugin directories, invent ad-hoc file-move scripts, risk corrupting shared knowledge vaults, accept generic AI prose, or manually wire telemetry hooks across coding tools. `agent-skills` delivers one cross-host platform of foundational skills, an **Agent Package Manager (`APM`)**, a plugin-wide **Local Loopback Web Console (`127.0.0.1`) for Setup & Doctor**, and **Multi-Store Telemetry Export** across **Google Antigravity**, **Claude Code**, **OpenAI Codex**, **Cursor**, **Grok Bot**, **OpenClaw**, and **Hermes Agent**. Humans get an interactive browser web page with live dry-run diff previews, while AI agents invoke the exact same deterministic Python engines via headless `--json` flags.

## Audience

`agent-skills` serves individual builders, knowledge workers, and multi-agent engineering teams.

- **Developers & Knowledge Workers**: Install and sync skill packages across all coding hosts via `APM`, automate `0-inbox/` filing, `4-archives/` transitions, and Area `Map of Content (MOC)` indexing in their PARA vault, and keep every drafted document in their authentic writing voice.
- **Autonomous & Interactive AI Coding Agents**: Invoke deterministic `--json` CLIs for hash-verified file moves, vault operations, style linting, package inspection, and workspace diagnostics without bloating prompt context.
- **Platform & Product Observability Leads**: Wire host hooks across Antigravity, Claude Code, Codex, Cursor, and Hermes to fan out eval-ready session traces to **Langfuse** and feature-path / funnel observability events to **PostHog**, plus backfill existing local transcripts.

## Problem

Builders running multiple AI coding hosts hit five recurring operational failures without a unified platform.

1. **Fragmented Multi-Host Setup & Package Drift**: Installing, pinning, updating, or removing plugins, rules, hooks, and MCP servers across Antigravity, Claude Code, Codex, Cursor, OpenClaw, and Hermes requires manual JSON/TOML surgery with high risk of clobbering existing host configs or polluting Global, Project, and Vault storage boundaries.
2. **Destructive File & Link Drift**: Manual shell moves overwrite colliding targets, lose rollback copies on partial failure, and break relative Markdown links or stable UUID reference anchors.
3. **Manual Vault Triage, Misplaced Archives & Stale MOCs**: Ad-hoc note prompts create `0-inbox/archive/` shadow duplicates, scatter or flatten archived `Project` trees instead of placing them cleanly in `4-archives/`, let Area Maps of Content go stale, or corrupt structured `daily-tasks` work records.
4. **Generic AI Prose**: Agents slip em-dashes, contrast formulas, and clichés into human-readable documents without deterministic style gates or edit-diff learning.
5. **Unwired Host Hooks & Stranded Telemetry**: Teams want **Langfuse** for trace-based agent evaluations and **PostHog** for basic app observability and feature user-path tracking, yet lack a safe cross-host hook installer, live store connectivity tester, and deduplicated historical transcript backfill.

## Solution

`agent-skills` combines the `Sibling Facade Skills` topology (`agent-package-manager`, `manage-vault`, `write-like-me`, and `agent-telemetry` alongside peer utility skill `manage-file-operations`) with a shared four-tab local loopback Web Console (`127.0.0.1`) and `--json` CLI suite grounded in [DESIGN.md](design/DESIGN.md).

1. **Three-Scope Foundation, Guided Setup & Unified Doctor (`Group 00`)**: Separates **Global** (`~/.nyssa-ai/`), optional **Project** (`<repo_root>/.nyssa-ai/`), and optional **Vault** (`vault_root`), merges layered JSON configuration, and provides **Tab 1 (Unified Doctor Dashboard)** and **Tab 2 (Guided Setup Wizard)** in the local Web Console alongside headless `--json` diagnostics.
2. **Agent Package Manager (`agent-package-manager`, `Group 01`)**: Exclusive cross-host package management owner across all NyssaAI plugins, unifying Microsoft `apm` CLI workflows (`apm.yml`, `apm.lock.yaml`, marketplaces, `apm deps list`, `apm outdated`, `apm install --frozen`, and `.nyssa-ai/agent-skills/config.json` `"apm"` agent preferences) with the bundled `scripts/apm.py` engine (SHA-256 `lock.json`, native Claude/Codex marketplace-cache discovery, canonical `rules/nyssa-baseline.md` deduplication, non-destructive hook/rule/MCP merges with `.temp/` rollback backups, and **Tab 3: APM Catalog & Host Matrix Web Console**).
3. **Safe File Operations (`manage-file-operations`, `Group 02`)**: Executes SHA-256 hash-verified moves, copies, renames, and archives with `.temp/` rollback journals and reference-safe link repair.
4. **Automated PARA Filing, Archiving & MOC Indexing (`manage-vault`, `Group 03` & `Group 04`)**: Automates `0-inbox/` filing, enforces canonical `4-archives/` placement (`4-archives/<project>/` bundles and flat archived notes / `Source Record` companions), generates and splits L0/L1 Area Maps of Content, and audits directories, SKOS glossaries, frontmatter, and links while preserving `daily-tasks` `RecordKind` records.
5. **Scoped Writing Voice (`write-like-me`, `Group 05`)**: Resolves atomic `Writing Voice Profile` directories, enforces deterministic style rules, scaffolds privacy-guarded profiles, and extracts candidate rules from approved user edit diffs.
6. **Multi-Store Telemetry, Host Hooks & Feature-Path Observability (`agent-telemetry`, `Group 06`)**: Wires host hooks across AGY, Claude Code, Codex, Cursor, and Hermes via **Tab 4 (Telemetry & Store Web Console)**, fans out eval-ready OTLP traces to **Langfuse** and feature/user-path events to **PostHog** (plus custom OTLP stores), validates live store connectivity, and backfills existing local transcripts via `Trace Export Watermark` ledgers.

## Boundaries

`agent-skills` owns package management, setup/diagnostics, file safety, PARA vault automation, writing voice, and telemetry export setup while respecting strict external boundaries.

- **Telemetry Export Only (Not an Evaluation Runner)**: `agent-telemetry` configures host hooks, validates store connections, and exports live and historical traces to **Langfuse** (where users run evals) and **PostHog** (where users inspect app observability, feature adoption, and user paths). It never executes LLM-as-a-judge or dataset evaluations itself, and never builds local web analytics dashboards.
- **No Live Daily Task Planning**: Live daily planning, check-ins, and `Task` state transitions belong to `daily-tasks`; `manage-vault` preserves structured work records intact.
- **No External Mail or Calendar Sync Daemon**: External mail and calendar services govern live state; `manage-vault` retains immutable local `Source Record` snapshots only as durable evidence.
- **No Unreviewed Host Config Clobbering**: `APM` and `agent-telemetry` never overwrite host settings without saving a timestamped `.temp/` backup and supporting dry-run unified diff previews.

## Success

Observable outcomes confirm that `agent-skills` is operating as designed.

- **Zero Storage or Host Config Corruption**: **0** `.nyssa-ai/` files in `vault_root`, **0** runtime writes in `plugin_root`, and **100%** reversibility on `APM` and telemetry host-hook merges via `.temp/` rollback snapshots.
- **Dual Human Web UI & Agent CLI Parity**: Every Setup/Doctor, `APM`, and Telemetry workflow runs in a CSRF-guarded local browser page (`127.0.0.1`) with zero external runtime dependencies and exposes an identical `--json` non-interactive contract for agents.
- **Deterministic Vault & Style Integrity**: **100%** of drafted prose passes `lint_style.py` with zero hard errors, and automated inbox filing, `4-archives/` transitions, and `Map of Content (MOC)` updates pass `validate_vault.py`.
- **Verified Multi-Store Fan-Out & Zero-Duplicate Backfill**: Live test pings verify HTTP 2xx acceptance on configured **Langfuse** and **PostHog** sinks, and repeated transcript backfills emit **0** duplicate events or spans.

## Core Concepts & Macro-Flows

Canonical domain vocabulary lives in [GLOSSARY.md](GLOSSARY.md), visual/Web UI design tokens and page wireframes live in [DESIGN.md](design/DESIGN.md), and cross-feature domain models (`C-01` to `C-07`) live under `docs/concepts/`:

- [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](concepts/c-01-three-scope-configuration-and-storage-boundaries.md): Three user-facing scopes (`Global`, `Project`, `Vault`), layered JSON settings, loopback Web Console architecture, and headless `--json` CLI parity.
- [C-02: Multi-platform harness-adapter Packaging & Host Smoke Verification](concepts/c-02-multi-host-harness-adapter-packaging.md): Root manifest projection, staged `.temp/dist/` distributions, packaging conformance checks, and isolated host startup probes.
- [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md): Encrypted multi-sink custody (`Langfuse`, `PostHog`, `OTLP`), cross-host hook installation, live connectivity validation, feature-path event mapping, and watermarked transcript backfill.
- [C-04: Non-Destructive File Operations & Reference-Safe Link Repair](concepts/c-04-non-destructive-file-operations-and-link-repair.md): Collision-safe moves, copies, renames, and archives with SHA-256 verification, `.temp/` journals, and UUID-preserving link repair.
- [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md): Deterministic `0-inbox/` filing, canonical `4-archives/` placement, automatic L0/L1 `Map of Content (MOC)` indexing, and work-record preservation.
- [C-06: Scoped Writing Voice Precedence & Deterministic Style Calibration](concepts/c-06-scoped-writing-voice-and-style-calibration.md): Atomic `Writing Voice Profile` selection, layered style checks, privacy-guarded profile scaffolding, and edit-diff rule extraction.
- [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md): Registry/GitHub/local package resolution, SHA-256 lockfiles, per-host skill/rule/hook/MCP projection with `.temp/` rollback backups, and catalog publishing.

## Features

The feature progress table, checklist summary, feature guides, and Web Console actor use cases live in [features.md](features.md) and [features/](features/).

## Architecture & Runtime Constraints

- **Python 3.12+ Stdlib-First Engine**: Core CLIs (`src/setup_doctor/`, `src/package_manager/`, `src/file_operations/`, `src/manage_vault/`, `src/writing_voice/`, `src/telemetry/`, `src/host_doctor/`), lifecycle `hooks/`, and maintainer scripts (`scripts/assemble.py`, `scripts/validate.py`) run on stock Python 3.12+ across Windows, macOS, and Linux with zero mandatory third-party runtime packages, Node.js builds, or C extensions.
- **Local Loopback Web Console (`127.0.0.1`)**: Served via `http.server.ThreadingHTTPServer` on an ephemeral loopback port, protected by a per-launch `X-Nyssa-Token` CSRF header, and backed by the same typed JSON view models serialized by headless `--json` subcommands.
- **Secret Custody & Multi-Store Telemetry**: Credentials seal under `~/.nyssa-ai/` using FormatVersion 2 AES-256-GCM encryption; telemetry fans out via stdlib HTTP to Langfuse OTLP/HTTP, PostHog Batch/Capture, and generic OTLP/HTTP endpoints.
- **Licensing**: Distributed under the Apache License 2.0 (`LICENSE`).
