---
id: C-07
kind: macro-flow
status: active
---

# C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge

## Summary

Provides a unified `Agent Package Manager (APM)` across **Google Antigravity (`AGY`)**, **Claude Code**, **OpenAI Codex**, **Cursor**, **Grok Bot**, **OpenClaw**, and **Hermes Agent**. Instead of copying skill folders and hand-merging host JSON, TOML, or YAML files per platform, users and agents install, update, pin, remove, scaffold, and publish packages from one deterministic engine backed by SHA-256 lockfiles (`lock.json`), `.temp/` rollback backups, and **Tab 3 (APM Catalog & Host Matrix Web Console)**.

## Core Model / Stages

- **Multi-Source Package Resolution, Microsoft `apm` Orchestration & Lockfile Pinning**: Serves as the exclusive cross-host package manager across NyssaAI plugins, orchestrating Microsoft `apm` CLI (`apm.yml`, `apm.lock.yaml`, marketplaces, `apm deps list`, `apm outdated`, `apm install --frozen`, and layered `.nyssa-ai/agent-skills/config.json` `"apm"` agent preferences) alongside bundled `scripts/apm.py` catalog/GitHub/local installs locked in `~/.nyssa-ai/packages/lock.json`, with unified discovery across both flat plugin directories and native Claude/Codex marketplace-cache layouts.
- **Per-Host Component Projection, Baseline Deduplication & Non-Destructive Merge**: Projects each package's `skills/`, `always_on` `rules/`, lifecycle `hooks/`, and MCP server descriptors into every enabled host's native format while preserving unrelated user hooks, MCP servers, and host settings untouched, deduplicating identical `rules/nyssa-baseline.md` copies with `agent-skills` as the canonical keeper, and saving timestamped backups in `.temp/apm/backups/<op-id>/`.
- **Local Matrix Web Console & Headless `--json` Parity**: Renders **Tab 3** from [DESIGN.md](../design/DESIGN.md) showing per-package lock status, per-host component counts (`Skills | Rules | Hooks | MCP`), drift warnings, unified merge diff modals, and one-click rollback, mirrored 1-to-1 by `apm <subcommand> --json`.
- **Verified Package Scaffolding & Registry Publishing**: Scaffolds clean multi-host package layouts, runs packaging/security/link gates, signs SHA-256 release manifests, and publishes versioned entries to GitHub releases or catalog registries.

## Invariants & Rules

- Package installations never write into `vault_root`, never mutate a source plugin's own `plugin_root`, and never create self-loaded `.agents/` or `.hermes/` directories inside the package's own source `repo_root`.
- Host configuration merges (`~/.claude/settings.json`, `~/.codex/config.toml`, `hooks.json`, `.cursor/`, `.hermes/`) tag managed entries by package ID so uninstalling or rolling back removes only that package's entries while leaving user-authored entries byte-intact.
- Lockfile SHA-256 mismatches block silent execution during `install` or `sync` unless the user explicitly approves an upgrade (`update`).
- Published packages strip `.temp/`, `.nyssa-ai/`, `evals/`, `test/`, and local secret files before archive generation.

## Participating Features

- [F-00.04: Run Interactive Plugin Setup Wizard and Unified Doctor Web Console](../features/f-00.04/feature.md): Embeds live `APM` host drift status and links directly into Tab 3 (`APM Packages`).
- [F-01.01: Install and Pin Multi-Host Agent Packages with Lockfile Verification](../features/f-01.01/feature.md): Resolves, installs, updates, pins, lists, and removes packages across hosts with SHA-256 `lock.json` integrity.
- [F-01.02: Merge Host Hooks and Configs Non-Destructively with Rollback Backups](../features/f-01.02/feature.md): Merges and rolls back host hooks, `always_on` rules, and MCP server entries with `.temp/` backups and diff previews.
- [F-01.03: Inspect and Operate Agent Packages via Local Matrix Web Console](../features/f-01.03/feature.md): Delivers Tab 3 (`APM Catalog & Host Matrix Web Console`) and matching `--json` agent commands.
- [F-01.04: Scaffold and Publish Verified Agent Packages to Catalog Registries](../features/f-01.04/feature.md): Scaffolds multi-host packages, runs pre-publish verification, and publishes SHA-256 catalog releases.
- [F-09.01: Discover Plugin Lifecycle Hooks and Persist Per-Plugin Toggles](../features/f-09.01/feature.md): Discovers lifecycle hooks across installed packages and persists layered per-plugin and per-hook toggles.
- [F-09.02: Project Per-Plugin Hook Toggles Across Hosts with Lockfile Parity](../features/f-09.02/feature.md): Projects per-plugin hook toggles non-destructively across coding hosts with rollback backups and `lock.json` SHA-256 digest synchronization.
- [F-09.03: Operate Per-Plugin Hooks via Top-Level Web Tab and CLI](../features/f-09.03/feature.md): Exposes the top-level **Hooks** tab (`/#hooks`) in the Local Web Console, Chat UI summaries, and `apm.py hooks` CLI commands.
