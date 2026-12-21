---
id: C-02
kind: domain-model
status: active
---

# C-02: Multi-platform harness-adapter Packaging & Host Smoke Verification

## Summary

Projects one maintained source tree (`skills/`, `rules/`, `hooks/`, and `harness-adapters/`) across eleven supported AI coding hosts without self-loading generated host directories inside `repo_root`. Root manifests stay byte-synchronized with `plugin.json`, staged host distributions build under `.temp/dist/`, and deterministic validators plus headless smoke probes verify installation health across every exported skill.

## Core Model / Stages

- **Synchronized Root Manifests**: `scripts/assemble.py` projects canonical metadata from `plugin.json` across `hooks.json`, `hooks/hooks.json`, `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.cursor-plugin/plugin.json`, `.tessl-plugin/plugin.json`, and `gemini-extension.json`.
- **Staged Out-of-Repo Distributions**: Host-specific packages (`portable`, `antigravity`, and `hermes`) emit to `<repo_root>/.temp/dist/` (or an explicit `--output-dir`) for installation into target workspaces.
- **Installed Host Diagnostics & Smoke Probes**: Deterministic health checks inspect target host registrations and `SessionStart` hook wiring, while isolated `.temp/` sandbox probes execute native host CLIs to record `Candidate SHA-256`-pinned verification receipts.

## Invariants & Rules

- `repo_root` never hosts self-loaded `.agents/`, `.hermes/`, or `artifacts/` trees.
- Staged packages under `.temp/dist/` exclude development-only directories (`docs/`, `evals/`, `test/`, `.temp/`, `.nyssa-ai/`, and `CHANGELOG.md`).
- Every skill directory remains self-contained with flat typed `references/` (`foundation-*`, `workflow-*`, `rule-*`, `guide-*`), zero skill-escaping relative links, and co-located `scripts/*.py` wrappers.
- Release readiness requires fresh, candidate-pinned verification evidence for every required host row in `evals/matrix.json`.

## Participating Features

- [F-00.02: Assemble Staged Multi-platform harness-adapter Packages Outside Repository Root](../features/f-00.02/feature.md): Synchronizes root host manifests and stages `portable`, `antigravity`, and `hermes` distributions in `.temp/dist/`.
- [F-00.03: Diagnose Installed harness-adapter Health Across Target Hosts](../features/f-00.03/feature.md): Checks installed host registrations, `SessionStart` hook trust, and three-scope isolation outside `repo_root`.
- [F-00.04: Run Interactive Plugin Setup Wizard and Unified Doctor Web Console](../features/f-00.04/feature.md): Surfaces live multi-host drift diagnostics and one-click repairs in the Unified Doctor Web Console.
- [F-07.01: Validate Plugin Packaging Conformance and Waza Trigger Precision](../features/f-07.01/feature.md): Enforces directory allowlists, reference reachability, manifest parity, and Waza trigger specifications across all exported skills.
- [F-07.02: Run Headless Host Startup Probes with Pinned Evaluation Receipts](../features/f-07.02/feature.md): Automates isolated sandbox installs and headless CLI startup probes tied to the active candidate digest.
