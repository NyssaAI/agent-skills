# Development Plan

This document lists delivery steps in build order. [docs/features.md](../features.md) owns the user-facing feature catalog and functional groupings, [docs/design/DESIGN.md](../design/DESIGN.md) owns Web UI tokens and canonical four-tab wireframes, [docs/concepts/](../concepts/) owns domain models and cross-feature macro-flows (`C-01` to `C-07`), [docs/GLOSSARY.md](../GLOSSARY.md) records Ubiquitous Language, and [docs/product.md](../product.md) records product scope and runtime constraints. This plan sequences all thirty features into dependency-ordered delivery steps with architectural rationale, boundary guardrails, and runnable verification checkpoints.

---

## How to Use This Development Plan

* **Step IDs (`DP-pp.ss`):** Each delivery step uses `DP-pp.ss`, where `pp` is the two-digit Delivery Phase (`00` to `09`) in build order and `ss` is the sequential step (`01` to `99`) within that phase.
* **Target Linking:** Each step completes one parent feature guide (`[F-gg.nn](../features/f-gg.nn/feature.md)`), plus linked actor use cases (`UC-gg.nn.uu`) where defined.
* **Dependencies (`after:`):** Steps with prerequisites append `order -- after: DP-pp.ss` in inline code so `spec_cli.py sequence` resolves topological order and detects cycles.
* **Status & Coverage:** Check a step `[x]` only when implemented and verified. All `37` features in `docs/features.md` (`37` completed across `Phase 00` to `Phase 09`) have 1-to-1 coverage below.

---

## Steps

### Phase 00: Shipped Baseline Foundation, Packaging, Vault & Voice (`v0.7.9`)

- [x] DP-00.01: Establish three-scope path resolution (`Global` `user_home`, optional `Project` `repo_root`, and optional `Vault` `vault_root`), layered `.nyssa-ai/agent-skills/config.json` loading, and default Global `runtime/` precedence in `hooks/session-start.py` ([F-00.01](../features/f-00.01/feature.md))
    - Rationale: Every skill, validator, TUI screen, package installer, and telemetry hook relies on clean three-scope isolation and layered configuration precedence.
    - Concepts: Enforces [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../concepts/c-01-three-scope-configuration-and-storage-boundaries.md).
    - Gotchas: Never auto-probe retired `.nyssaai/` or `.nyssa/` directories, never read `NYSSA_PLUGIN_STATE_DIR`, and never write `.nyssa-ai/` into `vault_root` or `plugin_root`.
    - Verify: Run `pytest test/unit/test_session_start_runtime.py`.

- [x] DP-00.02: Project synchronized multi-host `harness-adapter` manifests and stage `portable`, `antigravity`, and `hermes` packages under `.temp/dist/` via `scripts/assemble.py` ([F-00.02](../features/f-00.02/feature.md)) `order -- after: DP-00.01`
    - Rationale: Multi-host distribution requires byte-synchronized descriptors without self-loading generated host directories inside `repo_root`.
    - Concepts: Enforces [C-02: Multi-Host harness-adapter Packaging & Host Smoke Verification](../concepts/c-02-multi-host-harness-adapter-packaging.md).
    - Gotchas: Reject `.agents/`, `.hermes/`, or `artifacts/` inside `repo_root` and strip development directories from `.temp/dist/`.
    - Verify: Run `python scripts/assemble.py check` and `pytest test/use_case/test_assemble.py`.

- [x] DP-00.03: Codify non-destructive file move, copy, rename, import, and archive conventions with identity checks and `-2`/`-3` collision suffixes in `skills/manage-file-operations/` ([F-02.01](../features/f-02.01/feature.md)) `order -- after: DP-00.01`
    - Rationale: Establishes behavioral safety rules shared across repository reorganizations and `manage-vault` operations.
    - Concepts: Enforces [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../concepts/c-01-three-scope-configuration-and-storage-boundaries.md) and [C-04: Non-Destructive File Operations & Reference-Safe Link Repair](../concepts/c-04-non-destructive-file-operations-and-link-repair.md).
    - Gotchas: Never overwrite distinct destination bytes, keep `.temp/` staging isolated, and carry forward prose `Document Maturity`.
    - Verify: Run `python evals/run.py validate`.

- [x] DP-00.04: Deliver operational `0-inbox/` classification rules into single working `PARA Category` destinations (now owned by `file-triage` under `skills/file-triage/`) ([F-03.01](../features/f-03.01/feature.md)) `order -- after: DP-00.01, DP-00.03`
    - Rationale: Defines the decision order (`1-projects/` through `4-archives/`) and ambiguity rules without creating shadow `0-inbox/archive/` duplicates.
    - Concepts: Implements [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md).
    - Gotchas: Never classify by file age, format, or `Document Maturity`; keep ambiguous items in `0-inbox/`.
    - Verify: Run `python evals/run.py validate`.

- [x] DP-00.05: Align `manage-vault` note reconciliation and protected revisions with `daily-tasks` structured `RecordKind` work records ([F-04.01](../features/f-04.01/feature.md)) `order -- after: DP-00.01, DP-00.03`
    - Rationale: Preserves `Project`, `Milestone`, `Task`, `External Blocker`, and `Daily Plan` records and `## Definition of Done` checklists intact during vault maintenance.
    - Concepts: Implements [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md).
    - Gotchas: Never write retired `task-state`, never require `document-maturity` on work records, and propose edits before modifying `canonical: true` notes.
    - Verify: Run `python evals/run.py validate`.

- [x] DP-00.06: Deliver immutable `.eml`, `.ics`, and transcript `Source Record` snapshot placement into canonical `2-areas/` subdirectories ([F-03.04](../features/f-03.04/feature.md)) `order -- after: DP-00.01, DP-00.03`
    - Rationale: Retains verbatim external provenance (`Message-ID`, `UID`, `SEQUENCE`, `DTSTAMP`) alongside linked summary notes.
    - Concepts: Implements [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md).
    - Gotchas: Never apply `write-like-me` rewrites to raw `Source Record` payloads and never create unapproved `Task` files automatically.
    - Verify: Run `python evals/run.py validate`.

- [x] DP-00.07: Build stdlib PARA vault directory scaffolder, `kebab-case` naming checker, and `3-resources/glossary/` SKOS validator in `src/manage_vault/` ([F-04.03](../features/f-04.03/feature.md)) `order -- after: DP-00.01`
    - Rationale: Provides deterministic structural verification via `skills/manage-vault/scripts/validate_vault.py`.
    - Concepts: Implements [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md).
    - Gotchas: Flag any `.nyssa-ai/` presence inside `vault_root` as an immediate error while allowing `vault_root/.temp/`.
    - Verify: Run `pytest test/unit/test_manage_vault_validator.py`.

- [x] DP-00.08: Implement atomic `Writing Voice Profile` bundle resolution (`explicit` -> `repo_root` -> `user_home` -> shipped baseline) in `src/writing_voice/config.py` ([F-05.01](../features/f-05.01/feature.md)) `order -- after: DP-00.01`
    - Rationale: Prevents contradictory tone blending across repository and personal scopes while providing a clean shipped fallback.
    - Concepts: Implements [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../concepts/c-01-three-scope-configuration-and-storage-boundaries.md) and [C-06: Scoped Writing Voice Precedence & Deterministic Style Calibration](../concepts/c-06-scoped-writing-voice-and-style-calibration.md).
    - Gotchas: Surface an explicit diagnostic on incomplete custom profile directories missing `VOICE.md` rather than silently blending scopes.
    - Verify: Run `pytest test/unit/test_writing_voice_linter.py`.

- [x] DP-00.09: Build deterministic `Writing Voice Profile` style checker (`src/writing_voice/linter.py` and `skills/write-like-me/scripts/lint_style.py`) ([F-05.02](../features/f-05.02/feature.md)) `order -- after: DP-00.01, DP-00.08`
    - Rationale: Enforces hard bans on em-dashes, contrast formulas, and AI clichés plus configurable paragraph adverb caps across drafted prose.
    - Concepts: Implements [C-06: Scoped Writing Voice Precedence & Deterministic Style Calibration](../concepts/c-06-scoped-writing-voice-and-style-calibration.md).
    - Gotchas: Mask YAML frontmatter, fenced code blocks, inline code spans, table delimiters, and blockquotes before scanning.
    - Verify: Run `pytest test/unit/test_writing_voice_linter.py`.

- [x] DP-00.10: Enforce packaging conformance, reference reachability, Allowed-Set `docs/` hygiene, and Waza trigger specs via `scripts/validate.py` ([F-07.01](../features/f-07.01/feature.md)) `order -- after: DP-00.02`
    - Rationale: Blocks broken internal links, escaped skill paths, machine-local path leaks, and trigger regressions in local and CI checks.
    - Concepts: Implements [C-02: Multi-Host harness-adapter Packaging & Host Smoke Verification](../concepts/c-02-multi-host-harness-adapter-packaging.md).
    - Gotchas: Keep zero skill-escaping links across all `skills/*/` Markdown files and zero machine-local paths in tracked assets.
    - Verify: Run `python scripts/validate.py`.

### Phase 01: Encrypted Secret Custody, Live OTLP Spans & Headless Host Doctor

- [x] DP-01.01: Build shared `otel` namespace registration, FormatVersion 2 AES-256-GCM secret custody, and authenticated header resolution in `src/telemetry/` ([F-06.01](../features/f-06.01/feature.md)) `order -- after: DP-00.01`
    - Rationale: Multi-store telemetry export (`Langfuse`, `PostHog`, `OTLP`) requires encrypted shared credentials (`~/.nyssa-ai/config-manifest.json` and sealed `otel.json`) ahead of live hooks and backfill exports.
    - Concepts: Implements Stage 1 of [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md).
    - Gotchas: High-Risk Surface (Security/Auth boundaries): seal secrets with authenticated associated data, build `Authorization: Basic <base64(pk:sk)>` from Langfuse keys, and never print plaintext secrets in status outputs.
    - Verify: Run `pytest test/unit/test_otel_telemetry.py` and `mypy --strict src/telemetry`.

- [x] DP-01.02: Implement fail-open `Stop` and `SessionEnd` OTLP/HTTP session and skill span exporter (`src/telemetry/span_payload.py`, `src/telemetry/span_exporter.py`, `hooks/otel-turn-exporter.py`) ([F-06.02](../features/f-06.02/feature.md)) `order -- after: DP-00.02, DP-01.01`
    - Rationale: Correlates `SessionStart` foundation delivery, active `SKILL.md` / `workflow-*.md` routing, and deterministic validator outcomes into Langfuse sessions when `telemetry.enabled === true`.
    - Concepts: Implements Stage 2 of [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md).
    - Gotchas: High-Risk Surface (Security/Auth boundaries): emit zero `<runtime_root>/usage/` directories or HTTP requests when `telemetry.enabled` is `false`; scrub tokens from attributes; and fail open (`{"decision": "allow"}`) on collector errors.
    - Verify: Run `pytest test/unit/test_otel_telemetry.py test/use_case/test_assemble.py`.

- [x] DP-01.03: Build headless cross-host `harness-adapter` health and three-scope isolation diagnostic module (`src/host_doctor/host_finding.py`, `src/host_doctor/doctor.py`) ([F-00.03](../features/f-00.03/feature.md)) `order -- after: DP-00.01, DP-00.02`
    - Rationale: Provides the core diagnostic state model consumed by Screen 1 (`Unified Doctor Dashboard`), `APM`, and headless smoke probes.
    - Concepts: Implements Stage 3 of [C-02: Multi-Host harness-adapter Packaging & Host Smoke Verification](../concepts/c-02-multi-host-harness-adapter-packaging.md).
    - Gotchas: Report static-only hosts without `SessionStart` support accurately as `on_demand_foundation` and flag any self-loaded `.agents/` / `.hermes/` inside `repo_root` or `.nyssa-ai/` inside `vault_root`.
    - Verify: Run `pytest test/unit/test_host_doctor.py` and `mypy --strict src/host_doctor`.

### Phase 02: Deterministic File Operations & Reference-Safe Link Repair

- [x] DP-02.01: Build SHA-256 hash-verified batch file operations (`plan`, `execute`, `resume`, `rollback`) with `.temp/` rollback journals in `src/file_operations/` and bundled `skills/manage-file-operations/scripts/file_ops.py` ([F-02.02](../features/f-02.02/feature.md)) `order -- after: DP-00.01, DP-00.03`
    - Rationale: Replaces fragile manual shell loops in `manage-file-operations` with transactional byte verification, collision `-2`/`-3` resolution, and idempotent resume support.
    - Concepts: Implements Stage 2 of [C-04: Non-Destructive File Operations & Reference-Safe Link Repair](../concepts/c-04-non-destructive-file-operations-and-link-repair.md) and [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../concepts/c-01-three-scope-configuration-and-storage-boundaries.md).
    - Gotchas: Reject any destination inside `plugin_root` or `.nyssa-ai/` inside `vault_root` pre-flight, stage rollback copies under `<active_root>/.temp/file-operations/<op-id>/`, and remove move/archive sources only after SHA-256 hashes match.
    - Verify: Run `pytest test/unit/test_file_operations.py` and `mypy --strict src/file_operations`.

- [x] DP-02.02: Implement relative Markdown link, wikilink, and `<!-- ref: UUID -->` anchor-preserving link repair in `src/file_operations/link_repair.py` wired into `file_ops.py` ([F-02.03](../features/f-02.03/feature.md)) `order -- after: DP-02.01`
    - Rationale: Ensures directory reorganizations and file copies across `repo_root` and `vault_root` never leave broken relative links or altered UUID reference comments.
    - Concepts: Implements Stage 3 of [C-04: Non-Destructive File Operations & Reference-Safe Link Repair](../concepts/c-04-non-destructive-file-operations-and-link-repair.md).
    - Gotchas: Ignore fenced code blocks and external URLs, update inbound and outbound links on `move`/`rename`/`archive`, update only the new copy's outbound links on `copy`, and preserve UUID HTML anchors byte-for-byte.
    - Verify: Run `pytest test/unit/test_file_operations.py` and `python scripts/validate.py`.

### Phase 03: Deterministic PARA Vault Frontmatter & Link Auditing

- [x] DP-03.01: Extend `src/manage_vault/` (`frontmatter_rules.py`, `link_rules.py`, `validator.py`) and `skills/manage-vault/scripts/validate_vault.py` with `RecordKind` vs. `Document Maturity` frontmatter audits, `--migrate-dry-run` diffs, and broken link detection ([F-04.04](../features/f-04.04/feature.md)) `order -- after: DP-00.05, DP-00.07`
    - Rationale: Closes the gap between `manage-vault`'s directory/glossary checks and its frontmatter and navigation contracts.
    - Concepts: Implements Stage 4 of [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md).
    - Gotchas: Never require `document-maturity` on `daily-tasks` `RecordKind` work records, keep `--migrate-dry-run` read-only on disk, and ignore links inside fenced code blocks.
    - Verify: Run `pytest test/unit/test_manage_vault_frontmatter_and_links.py test/unit/test_manage_vault_validator.py`.

### Phase 04: Writing Voice Profile Lifecycle, Edit-Diff Learning & Headless Host Probes

- [x] DP-04.01: Implement scoped `Writing Voice Profile` scaffolding, `.gitignore` repository privacy guards, structural `VOICE.md` checks, and `.temp/` backup snapshots in `src/writing_voice/profile_manager.py` ([F-05.03](../features/f-05.03/feature.md)) `order -- after: DP-00.01, DP-00.08`
    - Rationale: Protects private writing samples from leaking into public Git repositories and guarantees recoverable `.temp/` backups before any profile mutation.
    - Concepts: Implements Stage 3 of [C-06: Scoped Writing Voice Precedence & Deterministic Style Calibration](../concepts/c-06-scoped-writing-voice-and-style-calibration.md) and [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../concepts/c-01-three-scope-configuration-and-storage-boundaries.md).
    - Gotchas: Block `vault_root` and `plugin_root` targets pre-flight, refuse unignored `repo_root` profile writes unless `--shared-repo-profile` is passed, and flag retired `STYLE.md` files.
    - Verify: Run `pytest test/unit/test_writing_voice_profile_and_diff.py` and `mypy --strict src/writing_voice`.

- [x] DP-04.02: Implement deterministic user edit-diff rule extractor (`src/writing_voice/edit_diff.py` and `lint_style.py diff-edits`) separating repeatable style patterns from factual edits and quotes ([F-05.04](../features/f-05.04/feature.md)) `order -- after: DP-00.09, DP-04.01`
    - Rationale: Converts approved user revisions on agent drafts into cited candidate `VOICE.md` preferences and `lint-rules.json` rules without mutating profiles silently.
    - Concepts: Implements Stage 3 of [C-06: Scoped Writing Voice Precedence & Deterministic Style Calibration](../concepts/c-06-scoped-writing-voice-and-style-calibration.md).
    - Gotchas: Strip YAML frontmatter, fenced code blocks, blockquotes, and `Source Record` headers before diffing; filter out date/number/entity changes; and stage candidate patches in `.temp/agent-skills/writing-voice/`.
    - Verify: Run `pytest test/unit/test_writing_voice_profile_and_diff.py`.

- [x] DP-04.03: Build isolated `.temp/` sandbox headless host startup probe runner (`src/host_doctor/startup_probe.py` and `evals/probe_hosts.py`) emitting `Candidate SHA-256`-pinned receipts compatible with `evals/report.py` ([F-07.02](../features/f-07.02/feature.md)) `order -- after: DP-00.02, DP-00.10, DP-01.03`
    - Rationale: Automates out-of-repo sandbox installation and native CLI `H01`–`H03` smoke probes while recording unavailable or unauthenticated hosts honestly as `incomplete` attempts.
    - Concepts: Implements Stage 3 of [C-02: Multi-Host harness-adapter Packaging & Host Smoke Verification](../concepts/c-02-multi-host-harness-adapter-packaging.md).
    - Gotchas: Never forge passing receipts when a host CLI is missing or unauthenticated, and pin every receipt to `evals/report.py` `candidate_sha256()`.
    - Verify: Run `pytest test/unit/test_startup_probe.py`.

### Phase 05: Automated PARA Inbox Filing, Canonical Archiving & MOC Indexing

- [x] DP-05.01: Build deterministic `0-inbox/` filing runner (`src/manage_vault/inbox_filer.py` and `manage-vault` CLI `file-inbox`) folding `filing-hint` and `context` into note bodies, holding ambiguous captures in `0-inbox/`, and routing resolved captures via hash-verified moves ([F-03.02](../features/f-03.02/feature.md)) `order -- after: DP-00.04, DP-02.01, DP-02.02`
    - Rationale: Automates inbox triage deterministically via `file-triage` without creating `0-inbox/archive/` shadow duplicates or unapproved `Task` records.
    - Concepts: Implements Stage 1 of [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md) and [C-04: Non-Destructive File Operations & Reference-Safe Link Repair](../concepts/c-04-non-destructive-file-operations-and-link-repair.md).
    - Gotchas: Never promote `Document Maturity` or `canonical` authority during inbox filing, never auto-author `Task` records, and keep unresolved captures untouched in `0-inbox/`.
    - Verify: Run `pytest test/unit/test_para_workflows_cli.py` and `mypy --strict src/manage_vault`.

- [x] DP-05.02: Build deterministic `4-archives/` lifecycle placement and reactivation runner (`src/manage_vault/archive_manager.py` and `manage-vault` CLI `archive` / `reactivate`) enforcing intact `4-archives/<project-folder>/` bundles, flat archived notes, and `Source Record` companion metadata ([F-03.03](../features/f-03.03/feature.md)) `order -- after: DP-00.05, DP-02.01, DP-02.02`
    - Rationale: Guarantees archived projects, notes, and native `Source Record` snapshots land in exact canonical `4-archives/` locations without flattening projects, inventing `4-archives/projects/` or year subfolders, or mutating raw `.eml`/`.ics` bytes.
    - Concepts: Implements Stage 2 of [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md) and [C-04: Non-Destructive File Operations & Reference-Safe Link Repair](../concepts/c-04-non-destructive-file-operations-and-link-repair.md).
    - Gotchas: Halt on `4-archives/<project-folder>/` directory collisions instead of merging; stamp archive frontmatter on `project-index.md` only for projects; block auto-archiving Area MOCs or `2-areas/daily-plans/`; and record prior archive provenance in dated body history upon reactivation.
    - Verify: Run `pytest test/unit/test_para_workflows_cli.py` and `mypy --strict src/manage_vault`.

- [x] DP-05.03: Build automatic L0/L1 `Map of Content (MOC)` indexing and pruning runner (`src/manage_vault/moc_indexer.py` and `manage-vault` CLI `sync-mocs`) generating `00-<area>-index.md`, splitting `01-<subtopic>-index.md` at 15+ notes, linking active `Project` indexes, and pruning dead links ([F-04.02](../features/f-04.02/feature.md)) `order -- after: DP-00.07, DP-03.01, DP-05.02`
    - Rationale: Keeps Area and Resource navigation indexes accurate automatically while enforcing zero L2 maps, zero `00-*-index.md` files inside `1-projects/`, zero L0/L1 entry duplication, and non-destructive pruning.
    - Concepts: Implements Stage 3 of [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md).
    - Gotchas: Never delete or move underlying notes when pruning MOCs, archive retired sparse L1 maps via `DP-05.02` rather than deleting them, and require confirmation before changing policy prose in `canonical: true` MOCs.
    - Verify: Run `pytest test/unit/test_para_workflows_cli.py` and `validate_vault.py validate --check-frontmatter --check-links`.

### Phase 06: Plugin-Wide Local Web Console (`Setup / Doctor`) & Agent Package Manager (`APM`)

- [x] DP-06.01: Build zero-dependency Python loopback Web Console server (`127.0.0.1` + `X-Nyssa-Token` CSRF protection + `docs/design/DESIGN.md` tokens) serving `Tab 1 (Unified Doctor Dashboard)` and `Tab 2 (Guided Setup Wizard)` with `--json` parity in `src/setup_doctor/` ([F-00.04](../features/f-00.04/feature.md)) `order -- after: DP-00.01, DP-00.07, DP-01.03, DP-04.01`
    - Rationale: Establishes the shared four-tab local browser console, dry-run diff modal, backup workflow, and Tab 1/2 user experience ([UC-00.04.01](../features/f-00.04/uc-00.04.01-inspect-and-repair-via-doctor-dashboard.md), [UC-00.04.02](../features/f-00.04/uc-00.04.02-complete-first-run-setup-wizard.md)) shared by `APM` and `agent-telemetry`.
    - Concepts: Implements Stage 3 of [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../concepts/c-01-three-scope-configuration-and-storage-boundaries.md) and [C-02: Multi-Host harness-adapter Packaging & Host Smoke Verification](../concepts/c-02-multi-host-harness-adapter-packaging.md).
    - Gotchas: Bind strictly to `127.0.0.1`, require `X-Nyssa-Token` on all `POST /api/*` routes, and never apply repairs or setup writes before diff confirmation and backup snapshotting.
    - Verify: Run `pytest test/unit/test_setup_doctor_web.py` and `mypy --strict src/setup_doctor`.

- [x] DP-06.02: Build `Agent Package Manager (APM)` package resolver, SHA-256 `lock.json` governance, and `skills/agent-package-manager/SKILL.md` + Waza trigger suite (`src/package_manager/lockfile.py`, `src/package_manager/resolver.py`, `skills/agent-package-manager/scripts/apm.py`) ([F-01.01](../features/f-01.01/feature.md)) `order -- after: DP-00.01, DP-00.02, DP-00.10`
    - Rationale: Enables installing, updating, pinning, listing, verifying, and removing multi-host packages from registries, GitHub tags, or local paths with cryptographic lockfile integrity.
    - Concepts: Implements Stage 1 of [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md).
    - Gotchas: High-Risk Surface (Supply-Chain & Storage boundaries): verify SHA-256 digests against `lock.json` before activation, respect `--pin` locks on `update`, and block writes to `vault_root` or self-loading inside a package's own `repo_root`.
    - Verify: Run `pytest test/unit/test_apm_package_manager.py`, `python scripts/validate.py`, and `mypy --strict src/package_manager`.

- [x] DP-06.03: Build non-destructive per-host hook, rule, and MCP configuration merger with package-scoped attribution and `.temp/apm/backups/` rollback (`src/package_manager/host_merger.py`) ([F-01.02](../features/f-01.02/feature.md)) `order -- after: DP-06.02`
    - Rationale: Projects packages across AGY, Claude Code, Codex, Cursor, OpenClaw, and Hermes without clobbering user-authored `settings.json`, `config.toml`, `hooks.json`, or `mcp.json` entries.
    - Concepts: Implements Stage 2 of [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md).
    - Gotchas: Tag every merged entry by package ID so `apm remove` and `apm rollback` prune only package-owned keys while preserving user entries byte-for-byte.
    - Verify: Run `pytest test/unit/test_apm_package_manager.py` and `mypy --strict src/package_manager`.

- [x] DP-06.04: Deliver `Tab 3 (APM Catalog & Host Matrix Web Console)` ([UC-01.03.01](../features/f-01.03/uc-01.03.01-operate-packages-in-apm-matrix-tui.md)) with live search, per-host component inspector, merge diff modal, and `--json` parity (`src/package_manager/apm_cli.py`) ([F-01.03](../features/f-01.03/feature.md)) `order -- after: DP-06.01, DP-06.02, DP-06.03`
    - Rationale: Gives users browser-based visibility and one-click diff/pin/rollback control across all packages and six coding hosts inside the unified Web Console.
    - Concepts: Implements Stage 3 of [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md).
    - Gotchas: Enforce CSRF token checks on every package action and 1-to-1 field parity with `apm inspect --json`.
    - Verify: Run `pytest test/unit/test_apm_package_manager.py`.

- [x] DP-06.05: Build `apm init`, `apm pack`, and `apm publish` package scaffolding, security/hygiene pre-flight, and SHA-256 catalog registry publishing (`src/package_manager/publisher.py`) ([F-01.04](../features/f-01.04/feature.md)) `order -- after: DP-00.02, DP-00.10, DP-06.02`
    - Rationale: Completes the `APM` author loop so new packages pass multi-host validation and publish clean SHA-256 catalog entries without leaking `.temp/`, `.nyssa-ai/`, or secrets.
    - Concepts: Implements Stage 4 of [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md).
    - Gotchas: Fail closed on any secret match, machine-local path leak, skill-escaping link, or forbidden root directory before creating release archives.
    - Verify: Run `pytest test/unit/test_apm_package_manager.py`.

### Phase 07: Multi-Store Telemetry Fan-Out (`Langfuse` + `PostHog`), Host Hooks & Backfill Console

- [x] DP-07.01: Build pluggable multi-store fan-out pipeline (`TelemetrySink` contract with `TelemetrySinkLangfuse`, `TelemetrySinkPosthog` `/batch/` feature-path & `$ai_*` events, and `TelemetrySinkOtlpHttp`) in `src/telemetry/sinks.py` ([F-06.03](../features/f-06.03/feature.md)) `order -- after: DP-01.01, DP-01.02`
    - Rationale: Feeds **Langfuse** (for trace-based evaluations) and **PostHog** (for app observability, **User Paths**, and **Funnels**) simultaneously from one turn/event hook with isolated per-sink error handling.
    - Concepts: Implements Stage 2 of [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md).
    - Gotchas: High-Risk Surface (Security/Privacy boundaries): isolate per-sink failures so one unreachable store never blocks healthy stores; scrub secrets and raw `vault_root` note bodies across both OTLP attributes and PostHog properties; and never run evaluations inside `agent-skills`.
    - Verify: Run `pytest test/unit/test_multi_store_telemetry.py` and `mypy --strict src/telemetry`.

- [x] DP-07.02: Build cross-host telemetry hook and native OTel configurator across Antigravity (`AGY`), Claude Code, OpenAI Codex, Cursor, and Hermes with `.temp/telemetry/hook-backups/` rollback (`src/telemetry/host_hooks.py`) ([F-06.04](../features/f-06.04/feature.md)) `order -- after: DP-01.01, DP-06.03, DP-07.01`
    - Rationale: Automates safe, reversible hook setup (`SessionStart`, `PostToolUse`, `Stop`, `SessionEnd`) and native host OTel blocks across all coding platforms without embedding plaintext API keys into host files.
    - Concepts: Implements Stage 3 of [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md).
    - Gotchas: Preserve 100% of existing user hooks and TOML/JSON settings, keep secrets sealed in `~/.nyssa-ai/`, and support instant rollback via `--op-id`.
    - Verify: Run `pytest test/unit/test_multi_store_telemetry.py` and `mypy --strict src/telemetry`.

- [x] DP-07.03: Deliver top-level `skills/agent-telemetry/SKILL.md` + Waza trigger suite, `Tab 4 (Telemetry & Store Web Console)` ([UC-06.05.01](../features/f-06.05/uc-06.05.01-configure-stores-hooks-and-backfill-in-telemetry-tui.md)), live multi-store connectivity ping (`validate`), and watermarked historical transcript backfill (`discover` & `export`) (`src/telemetry/transcript_backfill.py`, `src/telemetry/telemetry_cli.py`, `skills/agent-telemetry/scripts/otel_traces.py`) ([F-06.05](../features/f-06.05/feature.md)) `order -- after: DP-06.01, DP-07.01, DP-07.02`
    - Rationale: Unifies multi-store credential setup, host hook wiring, live HTTP 2xx verification for Langfuse and PostHog, and zero-duplicate historical transcript backfill (`Trace Export Watermark`) in one local Web Console and `--json` agent CLI.
    - Concepts: Implements Stage 4 of [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md).
    - Gotchas: Read local AGY/Claude/Codex/Hermes transcripts strictly read-only, persist per-sink SHA-256 watermarks in `<runtime_root>/usage/exported-ledger.json`, and never expose secret tokens in Web UI GET payloads or `--json` outputs.
    - Verify: Run `pytest test/unit/test_multi_store_telemetry.py`, `python scripts/validate.py`, and `python scripts/assemble.py check`.

### Phase 08: Official Langfuse Enablement, Sealed MCP Brokering & Debug-Grade Trace Export

- [x] DP-08.01: Build stateless `Langfuse Auth Broker` (`src/telemetry/langfuse_mcp_bridge.py`, `src/telemetry/host_mcp.py`, `otel_traces.py mcp-bridge`, `otel_traces.py langfuse-cli`) with automatic and toggleable `"langfuse"` and `"langfuse-docs"` host MCP wiring, `?toolsets=` filtering, and dual OTLP + MCP `validate` checks ([F-08.01](../features/f-08.01/feature.md)) `order -- after: DP-01.01, DP-06.03, DP-07.03`
    - Rationale: Unlocks official Langfuse MCP tools (`116` tools + MCP Bundled Skills) and `@langfuse/cli` directly from sealed `otel.json` credentials across AGY, Claude Code, Codex, and Cursor without storing plaintext tokens on disk.
    - Concepts: Implements [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md).
    - Gotchas: High-Risk Surface (Security/Auth boundaries): resolve `langfuse_secret_key` strictly in memory, redact bearer/API tokens from all error payloads, preserve existing user MCP entries, and store backups under `<runtime_root>/backups/telemetry-mcp/`.
    - Verify: Run `pytest test/unit/test_langfuse_enablement.py` and `mypy --strict src/telemetry`.

- [x] DP-08.02: Build multi-channel upstream `langfuse/skills` detector, `npx skills add langfuse/skills` delegator (preserving both `langfuse` and `migrate-to-langfuse`), duplicate `APM` projection pruner, and explicit `agent-telemetry` skill routing handoffs (`src/telemetry/langfuse_companion.py`, `src/host_doctor/doctor.py`) ([F-08.02](../features/f-08.02/feature.md)) `order -- after: DP-06.02, DP-08.01`
    - Rationale: Eliminates duplicate `langfuse` skill prompt injections and missing `migrate-to-langfuse` workflows by delegating to upstream `npx skills add` and MCP Bundled Skills while retaining full-package `APM` fallback.
    - Concepts: Implements [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md).
    - Gotchas: Snapshot any pruned `APM` `langfuse` host folders into `<runtime_root>/backups/` before removal and never mutate `~/.agents/skills/` user directories during deduplication.
    - Verify: Run `pytest test/unit/test_langfuse_enablement.py` and `python scripts/validate.py`.

- [x] DP-08.03: Upgrade transcript parsing, Langfuse v4 OTLP span generation, and per-turn `Trace Export Watermark` backfill (`src/telemetry/transcript_parser.py`, `src/telemetry/turn_watermark.py`, `src/telemetry/span_payload.py`, `src/telemetry/transcript_backfill.py`) for debug-grade observability and sample-first previews ([F-08.03](../features/f-08.03/feature.md)) `order -- after: DP-01.02, DP-07.01, DP-07.03`
    - Rationale: Supplies official `langfuse` workflows (`error-analysis`, `topics`, `setting-up-evals`, `cost-optimization`, Agent Graph) with real timestamps, redacted `input`/`output`, tool exit/error context, `gen_ai.*` attributes, and `generation`/`agent`/`tool` observation types while preventing duplicate re-ingestion on growing live transcripts.
    - Concepts: Implements [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md).
    - Gotchas: Scrub secrets across every `input`, `output`, and tool detail attribute; honor `"metadata-only"` opt-down in `Capture Rules`; and maintain backward compatibility with `schemaVersion: 1` `exported-ledger.json` watermarks.
    - Verify: Run `pytest test/unit/test_langfuse_enablement.py test/unit/test_multi_store_telemetry.py` and `mypy --strict src`.

- [x] DP-08.04: Upgrade Antigravity multi-turn JSONL segmentation (`USER_INPUT`, `PLANNER_RESPONSE`, `GENERIC`) and emit cross-plugin ROI attributes (`nav.category`, `factory.asset_kind`, `factory.asset_path`, `cli.outcome`, `cited_rule_ids`) (`src/telemetry/roi_attributes.py`, `src/telemetry/transcript_parser.py`, `src/telemetry/span_payload.py`) ([F-08.04](../features/f-08.04/feature.md)) `order -- after: DP-08.03`
    - Rationale: Centralizes `product-factory` and cross-plugin ROI observability inside `agent-telemetry` without duplicate `Stop` hooks while eliminating `turn-1` trace collisions and phantom raw-line validator spans on Antigravity sessions.
    - Concepts: Implements [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md).
    - Gotchas: Unwrap lazy `call_mcp_tool` invocations for `codegraph_explore`, avoid marking cleanly completed turns as failed after recovered intermediate tool errors, and scrub sensitive values on all ROI attributes.
    - Verify: Run `pytest test/unit/test_per_plugin_hooks_and_agy_roi.py` and `mypy --strict src/telemetry`.

### Phase 09: Per-Plugin Lifecycle Hook Management Across Hosts

- [x] DP-09.01: Build canonical plugin hook discovery, official host telemetry conflict detection, and layered Global/Project per-plugin hook toggle persistence (`src/package_manager/hook_discovery.py`, `src/package_manager/hook_toggles.py`) ([F-09.01](../features/f-09.01/feature.md)) `order -- after: DP-00.01, DP-06.02, DP-07.02`
    - Rationale: Gives users and agents one grouped inventory of every plugin's lifecycle hooks (`PreToolUse`, `SessionStart`, `Stop`, `SessionEnd`) and guards against double-exporting traces when official host integrations are active.
    - Concepts: Implements [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md) and [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md).
    - Gotchas: Refuse `.nyssa-ai/` hook writes inside `vault_root` and snapshot discovered host plugins into `~/.nyssa-ai/packages/store/` before pruning disabled hooks.
    - Verify: Run `pytest test/unit/test_per_plugin_hooks_and_agy_roi.py` and `mypy --strict src/package_manager`.

- [x] DP-09.02: Build non-destructive multi-host per-plugin hook projector with dry-run unified diffs, Global runtime rollback backups, and `lock.json` SHA-256 digest refresh (`src/package_manager/hook_projector.py`) ([F-09.02](../features/f-09.02/feature.md)) `order -- after: DP-06.03, DP-09.01`
    - Rationale: Projects enabled hooks across Antigravity, Claude Code, Codex, Cursor, and Hermes without clobbering user-authored hooks or introducing `lock.json` drift.
    - Concepts: Implements [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md).
    - Gotchas: Omit unsupported `SessionEnd` entries from Antigravity `hooks.json`, preserve user hooks byte-for-byte via `_apm_package` and `_apm_hook_id` tags, and refresh `lock.json` `host_digests` on both apply and rollback.
    - Verify: Run `pytest test/unit/test_per_plugin_hooks_and_agy_roi.py`.

- [x] DP-09.03: Deliver top-level `Hooks` Web Console tab (`/#hooks`), Chat UI per-plugin Hooks summary, and `apm.py hooks` CLI subcommands (`src/setup_doctor/web_hooks_js.py`, `src/setup_doctor/web_hooks_api.py`, `src/setup_doctor/chat_renderer.py`, `src/package_manager/apm_tui.py`) ([F-09.03](../features/f-09.03/feature.md)) `order -- after: DP-06.01, DP-09.01, DP-09.02`
    - Rationale: Makes toggling, diffing, applying, and rolling back lifecycle hooks per plugin effortless across browser, chat, and headless CLI workflows.
    - Concepts: Implements [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../concepts/c-01-three-scope-configuration-and-storage-boundaries.md) and [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md).
    - Gotchas: Enforce `X-Nyssa-Token` CSRF validation on all `/api/hooks/*` POST endpoints and keep every Python module at or under 350 lines (`ARCH-FILE`).
    - Verify: Run `pytest test/unit/test_per_plugin_hooks_and_agy_roi.py` and `mypy --strict src`.

- [x] DP-09.04: Consolidate Microsoft `apm` CLI workflows into `agent-package-manager`, add unified native Claude/Codex marketplace-cache discovery (`src/package_manager/host_inventory.py`), fix `list_packages` multi-host reporting, and enforce canonical `agent-skills`-first `rules/nyssa-baseline.md` deduplication ([F-01.01](../features/f-01.01/feature.md), [F-00.03](../features/f-00.03/feature.md)) `order -- after: DP-06.02, DP-06.03, DP-09.03`
    - Rationale: Eliminates cross-plugin APM duplication (retiring `manage-apm` from `vps-operations`), aligns `apm.py doctor|list|skills|hooks` with Microsoft `apm` and marketplace-cache host layouts, and prevents repeated `nyssa-baseline.md` prompt injection across sibling plugins.
    - Concepts: Implements [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md) and [C-02: Multi-Host harness-adapter Packaging & Host Smoke Verification](../concepts/c-02-multi-host-harness-adapter-packaging.md).
    - Gotchas: Keep every Python module at or under 350 lines (`ARCH-FILE`), use `apm deps list [-g]` (never `apm list -g`), and keep `.nyssa-ai/agent-skills/config.json` as the canonical `"apm"` config owner with read-only legacy fallback.
    - Verify: Run `pytest test/unit/test_host_doctor.py test/unit/test_apm_package_manager.py`, `python3 scripts/assemble.py check`, and `python3 scripts/validate.py`.
