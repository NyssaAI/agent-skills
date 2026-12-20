---
id: C-01
kind: domain-model
status: active
---

# C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience

## Summary

Simplifies user-facing storage and settings into three distinct scopes: **Global (`~/.nyssa-ai/`, code `user_home`)**, **Project (`<repo_root>/.nyssa-ai/`, optional)**, and **Vault (`vault_root`, optional, zero `.nyssa-ai/` files)**, while protecting installed `plugin_root` assets as read-only and keeping mutable logs and ledgers under Global `~/.nyssa-ai/agent-skills/runtime/` by default. Static JSON configuration merges in deterministic layers from shipped defaults through Global (`user_home`) to Project (`repo_root`), while a shared view-model drives both the local loopback Web Console (`http://127.0.0.1:<port>`) for humans and `--json` CLI commands for AI agents.

## Core Model / Stages

- **Three User-Facing Scopes (+ Internal Plumbing Guards)**: **Global** (`user_home`, `~`) owns personal `.nyssa-ai/` defaults, `APM` lockfiles, encrypted telemetry sink credentials, default `runtime/` logs and `Trace Export Watermark` ledgers, and fallback `Writing Voice Profile` directories; **Project** (`repo_root`, optional) owns tracked source, Allowed-Set `docs/`, one `.temp/` tree, and project `.nyssa-ai/` overrides; **Vault** (`vault_root`, optional) owns pure PARA Markdown content. Read-only `plugin_root` protection remains an automatic internal guardrail.
- **Four-Level JSON Configuration Layering**: Dictionary settings in `config.json` and `lint-rules.json` deep-merge in order from shipped `plugin_root` defaults, to Global (`user_home`), to Project (`repo_root`), to non-persisted per-command CLI flags.
- **Dual Local Web Console & `--json` CLI Parity**: Plugin-wide setup, diagnostics, `APM`, and telemetry tabs bind to one typed state model grounded in [DESIGN.md](../design/DESIGN.md), offering a zero-dependency loopback web application (`127.0.0.1`) with dry-run diff modals and CSRF protection for humans alongside deterministic `--json` outputs for agents.

## Invariants & Rules

- `plugin_root` remains read-only and never receives user configuration, runtime logs, or `.temp/` scratch writes.
- `vault_root` contains zero `.nyssa-ai/` configuration, secrets, or runtime state; only `vault_root/.temp/` is permitted for disposable file-operation staging.
- Every Web Console mutation action (`Setup`, `Repair`, `Install`, `Wire Hooks`) validates an ephemeral per-launch `X-Nyssa-Token` CSRF header, offers a dry-run unified diff preview, and records a `.temp/` or `runtime/backups/` snapshot before modifying user or host files.
- Retired `.nyssaai/` and `.nyssa/` directories are never probed automatically, and `NYSSA_PLUGIN_STATE_DIR` is never read.

## Participating Features

- [F-00.01: Resolve Three-Scope Paths and Layered Plugin Configuration](../features/f-00.01/feature.md): Resolves Global, Project, and Vault scope boundaries, layered `config.json` merging, and default Global `runtime/` custody on startup.
- [F-00.04: Run Interactive Plugin Setup Wizard and Unified Doctor Web Console](../features/f-00.04/feature.md): Serves Tab 1 (`Unified Doctor Dashboard`) and Tab 2 (`Guided Setup Wizard`) in a local loopback browser app alongside headless `--json` setup and repair commands.
- [F-02.01: Enforce Non-Destructive File Operations and Collision Naming Rules](../features/f-02.01/feature.md): Prevents writes to `plugin_root` and isolates intermediate staging inside `.temp/`.
- [F-02.02: Execute Hash-Verified File Moves with Resumable Rollback Journals](../features/f-02.02/feature.md): Stores rollback journals and staging manifests inside `.temp/` across Project (`repo_root`), Global runtime, or Vault (`vault_root`).
- [F-05.01: Resolve Scoped Writing Voice Profiles with Shipped Baseline Fallback](../features/f-05.01/feature.md): Resolves `Writing Voice Profile` directories across Project (`repo_root`), Global (`user_home`), and read-only `plugin_root` defaults.
- [F-05.03: Scaffold Scoped Writing Voice Profiles with Repository Privacy Guards](../features/f-05.03/feature.md): Verifies `.gitignore` privacy exclusions in Project (`repo_root`) and backs up prior profiles under `.temp/`.
- [F-09.03: Operate Per-Plugin Hooks via Top-Level Web Tab and CLI](../features/f-09.03/feature.md): Extends the CSRF-guarded loopback Web Console, Chat UI, and `--json` CLI with a top-level per-plugin Hooks surface.
