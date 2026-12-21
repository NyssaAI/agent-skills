# Product Feature Progress

| Feature Group | Complete / Total | % Complete |
| --- | --- | --- |
| Group 00: Three-Scope Foundation, Guided Setup & Plugin Doctor | 4 / 4 | 100% |
| Group 01: Agent Package Manager Across Coding Hosts | 4 / 4 | 100% |
| Group 02: Safe File Operations & Link Integrity | 3 / 3 | 100% |
| Group 03: PARA Inbox Filing, Lifecycle Archiving & Source Records | 4 / 4 | 100% |
| Group 04: PARA Vault Navigation, MOC Indexing & Validation | 4 / 4 | 100% |
| Group 05: Writing Voice Drafting & Profile Calibration | 4 / 4 | 100% |
| Group 06: Multi-Store Telemetry, Host Hooks & Feature-Path Observability | 5 / 5 | 100% |
| Group 07: Plugin Conformance & Host Smoke Verification | 2 / 2 | 100% |
| Group 08: Langfuse MCP Brokering & Debug-Grade Trace Export | 4 / 4 | 100% |
| Group 09: Per-Plugin Lifecycle Hook Management Across Hosts | 3 / 3 | 100% |
| **Overall** | **37 / 37** | **100%** |

---

## How to Use This Feature Inventory

This document catalogs `agent-skills` capabilities in plain, user-focused language across eight single-concern domain groups.

| Numbering Pattern | Canonical Name | Segment Definitions | Path / Location |
| :--- | :--- | :--- | :--- |
| **`C-nn`**<br>*(e.g. `C-01`)* | **Concept ID** | • **`nn` = Concept Number** (`01` to `99`): Sequential atomic domain model or cross-feature macro-flow. | `docs/concepts/c-nn-short-slug.md` |
| **`F-gg.nn`**<br>*(e.g. `F-01.02`)* | **Feature ID** | • **`gg` = Feature Group** (`00` to `99`): Cohesive functional area clustering related features (`00` = Foundation).<br>• **`nn` = Feature Number** (`01` to `99`): Sequential feature within that Feature Group. | `docs/features/f-gg.nn/feature.md` |
| **`UC-gg.nn.uu`**<br>*(e.g. `UC-01.03.01`)* | **Use Case ID** | • **`gg` = Feature Group** (`00` to `99`): Inherited from parent Feature.<br>• **`nn` = Feature Number** (`01` to `99`): Inherited from parent Feature.<br>• **`uu` = Use Case Number** (`01` to `99`): Sequential actor workflow and screen layout flow within `F-gg.nn`. | `docs/features/f-gg.nn/uc-gg.nn.uu-short-slug.md` |
| **`DP-pp.ss`**<br>*(e.g. `DP-01.03`)* | **Development Plan Step ID** | • **`pp` = Stage** (`00` to `99`): Technical delivery stage in build order.<br>• **`ss` = Step** (`01` to `99`): Ordered unit of delivery work within Stage `pp` that completes target `UC-gg.nn.uu`s (or `F-gg.nn` fallback). | `docs/plans/development-plan.md` |

* **User-Focused Language:** Describe features in plain, outcome-focused language grounded in [GLOSSARY.md](GLOSSARY.md) and [DESIGN.md](design/DESIGN.md).
* **Feature Naming:** Use Title Case phrases (3 to 13 words) starting with a concrete operational verb for one atomic capability. Avoid vague leading verbs, `A, B & C` grab-bag lists, plumbing jargon, 1 to 2 word stubs, and user-story clauses.
* **Checklist Summary:** Keep `## Feature Checklist Summary` scannable with `- [ ] F-gg.nn: Feature Title` only.
* **Status:** Mark an item complete (`[x]`) only when the capability is implemented, documented, and verified.

---

## Feature Checklist Summary

### Group 00: Three-Scope Foundation, Guided Setup & Plugin Doctor

- [x] F-00.01: Resolve Three-Scope Paths and Layered Plugin Configuration
- [x] F-00.02: Assemble Staged Multi-platform harness-adapter Packages Outside Repository Root
- [x] F-00.03: Diagnose Installed harness-adapter Health Across Target Hosts
- [x] F-00.04: Run Interactive Plugin Setup Wizard and Unified Doctor Web Console

### Group 01: Agent Package Manager Across Coding Hosts

- [x] F-01.01: Install and Pin Multi-Host Agent Packages with Lockfile Verification
- [x] F-01.02: Merge Host Hooks and Configs Non-Destructively with Rollback Backups
- [x] F-01.03: Inspect and Operate Agent Packages via Local Matrix Web Console
- [x] F-01.04: Scaffold and Publish Verified Agent Packages to Catalog Registries

### Group 02: Safe File Operations & Link Integrity

- [x] F-02.01: Enforce Non-Destructive File Operations and Collision Naming Rules
- [x] F-02.02: Execute Hash-Verified File Moves with Resumable Rollback Journals
- [x] F-02.03: Repair Relative Markdown Links and Stable Reference Anchors

### Group 03: PARA Inbox Filing, Lifecycle Archiving & Source Records

- [x] F-03.01: Classify Inbox Capture Items into Canonical PARA Categories
- [x] F-03.02: Automate Deterministic Inbox Filing into Resolved PARA Destinations
- [x] F-03.03: Archive Vault Projects and Notes into Canonical Archive Locations
- [x] F-03.04: Import Source Record Snapshots with Immutable Native Payloads

### Group 04: PARA Vault Navigation, MOC Indexing & Validation

- [x] F-04.01: Reconcile Vault Notes While Preserving Structured Work Records
- [x] F-04.02: Generate and Synchronize Area Maps of Content Automatically
- [x] F-04.03: Validate Mandatory PARA Directories and SKOS Glossary Structure
- [x] F-04.04: Audit Vault Frontmatter Fields and Broken Internal Links

### Group 05: Writing Voice Drafting & Profile Calibration

- [x] F-05.01: Resolve Scoped Writing Voice Profiles with Shipped Baseline Fallback
- [x] F-05.02: Enforce Deterministic Writing Style Rules Across Drafted Artifacts
- [x] F-05.03: Scaffold Scoped Writing Voice Profiles with Repository Privacy Guards
- [x] F-05.04: Extract Candidate Writing Voice Rules from Approved Edit Diffs

### Group 06: Multi-Store Telemetry, Host Hooks & Feature-Path Observability

- [x] F-06.01: Register Shared OpenTelemetry Configuration and Encrypted Collector Credentials
- [x] F-06.02: Export Opt-In Session and Skill Spans via OpenTelemetry
- [x] F-06.03: Export Feature-Path Events and Traces Across PostHog and Multi-Store Sinks
- [x] F-06.04: Configure Telemetry Hooks Across Supported AI Coding Hosts
- [x] F-06.05: Verify Store Connectivity and Backfill Historical Agent Transcripts

### Group 07: Plugin Conformance & Host Smoke Verification

- [x] F-07.01: Validate Plugin Packaging Conformance and Waza Trigger Precision
- [x] F-07.02: Run Headless Host Startup Probes with Pinned Evaluation Receipts

### Group 08: Langfuse MCP Brokering & Debug-Grade Trace Export

- [x] F-08.01: Broker Sealed Credentials to Official Langfuse MCP and CLI
- [x] F-08.02: Delegate Upstream Langfuse Skill Installation and Prune Duplicate Projections
- [x] F-08.03: Export Debug-Grade Langfuse v4 Spans and Turn-Watermarked Backfills
- [x] F-08.04: Parse Antigravity Multi-Turn Transcripts and Emit Cross-Plugin ROI Spans

### Group 09: Per-Plugin Lifecycle Hook Management Across Hosts

- [x] F-09.01: Discover Plugin Lifecycle Hooks and Persist Per-Plugin Toggles
- [x] F-09.02: Project Per-Plugin Hook Toggles Across Hosts with Lockfile Parity
- [x] F-09.03: Operate Per-Plugin Hooks via Top-Level Web Tab and CLI

---

## Feature Inventory

### Group 00: Three-Scope Foundation, Guided Setup & Plugin Doctor

**F-00.01: Resolve Three-Scope Paths and Layered Plugin Configuration**  
Separate personal defaults, project repositories, and PARA knowledge vaults across three user-facing scopes (**Global** `~/.nyssa-ai/`, **Project** `<repo_root>/.nyssa-ai/`, and **Vault** `vault_root`) with deep-merged JSON configuration from Global (`user_home`) to Project (`repo_root`).  
[Feature Guide: Resolve Three-Scope Paths and Layered Plugin Configuration](features/f-00.01/feature.md)

**F-00.02: Assemble Staged Multi-platform harness-adapter Packages Outside Repository Root**  
Synchronize tracked root host manifests from `plugin.json` and stage `portable`, `antigravity`, and `hermes` distributions in `.temp/dist/` without polluting `repo_root`.  
[Feature Guide: Assemble Staged Multi-platform harness-adapter Packages Outside Repository Root](features/f-00.02/feature.md)

**F-00.03: Diagnose Installed harness-adapter Health Across Target Hosts**  
Inspect target host installations, `SessionStart` hook trust, and three-scope storage boundaries across supported AI coding platforms with actionable repair guidance.  
[Feature Guide: Diagnose Installed harness-adapter Health Across Target Hosts](features/f-00.03/feature.md)

**F-00.04: Run Interactive Plugin Setup Wizard and Unified Doctor Web Console**  
Provide a zero-dependency local loopback Web Console (`127.0.0.1`) serving `Tab 1: Unified Doctor Dashboard` and `Tab 2: Guided Setup Wizard` with live dry-run diff modals, CSRF protection, and matching `--json` commands to configure Global/Project/Vault scopes, voice profiles, hosts, and telemetry.  
[Feature Guide: Run Interactive Plugin Setup Wizard and Unified Doctor Web Console](features/f-00.04/feature.md)

### Group 01: Agent Package Manager Across Coding Hosts

**F-01.01: Install and Pin Multi-Host Agent Packages with Lockfile Verification**  
Resolve, install, update, pin, list, and remove agent skill and plugin packages across Antigravity, Claude Code, Codex, Cursor, OpenClaw, and Hermes from registries, GitHub tags, or local folders with SHA-256 `lock.json` verification.  
[Feature Guide: Install and Pin Multi-Host Agent Packages with Lockfile Verification](features/f-01.01/feature.md)

**F-01.02: Merge Host Hooks and Configs Non-Destructively with Rollback Backups**  
Project and merge package skills, `always_on` rules, lifecycle hooks, and MCP server entries into host JSON, TOML, and YAML configurations while preserving unrelated user entries and recording `.temp/` rollback backups.  
[Feature Guide: Merge Host Hooks and Configs Non-Destructively with Rollback Backups](features/f-01.02/feature.md)

**F-01.03: Inspect and Operate Agent Packages via Local Matrix Web Console**  
Deliver `Tab 3: APM Catalog & Host Matrix Web Console` (and `--json` agent parity) to search packages, inspect per-host component counts and drift, preview host-config merge diffs, and trigger installs, updates, pins, or rollbacks.  
[Feature Guide: Inspect and Operate Agent Packages via Local Matrix Web Console](features/f-01.03/feature.md)

**F-01.04: Scaffold and Publish Verified Agent Packages to Catalog Registries**  
Scaffold compliant multi-host package skeletons, run pre-publish packaging and security checks, generate SHA-256 release manifests, and publish versioned entries to GitHub releases or catalog registries.  
[Feature Guide: Scaffold and Publish Verified Agent Packages to Catalog Registries](features/f-01.04/feature.md)

### Group 02: Safe File Operations & Link Integrity

**F-02.01: Enforce Non-Destructive File Operations and Collision Naming Rules**  
Protect files and folders during moves, copies, renames, imports, and archives with content-identity checks, `-2` and `-3` collision suffixes, `.temp/` scratch isolation, and `Document Maturity` preservation.  
[Feature Guide: Enforce Non-Destructive File Operations and Collision Naming Rules](features/f-02.01/feature.md)

**F-02.02: Execute Hash-Verified File Moves with Resumable Rollback Journals**  
Run batch file moves, copies, renames, and archives through a deterministic CLI that verifies SHA-256 digests, records `.temp/` rollback journals, and resumes interrupted runs safely.  
[Feature Guide: Execute Hash-Verified File Moves with Resumable Rollback Journals](features/f-02.02/feature.md)

**F-02.03: Repair Relative Markdown Links and Stable Reference Anchors**  
Rewrite affected relative Markdown links, wikilinks, and directory indexes across moved or copied files while preserving `<!-- ref: UUID -->` and `<!-- id: UUID -->` anchors untouched.  
[Feature Guide: Repair Relative Markdown Links and Stable Reference Anchors](features/f-02.03/feature.md)

### Group 03: PARA Inbox Filing, Lifecycle Archiving & Source Records

**F-03.01: Classify Inbox Capture Items into Canonical PARA Categories**  
Route unprocessed `0-inbox/` captures by operational use into `1-projects/`, `2-areas/`, `3-resources/`, or `4-archives/` while keeping one working copy and leaving ambiguous items in `0-inbox/`.  
[Feature Guide: Classify Inbox Capture Items into Canonical PARA Categories](features/f-03.01/feature.md)

**F-03.02: Automate Deterministic Inbox Filing into Resolved PARA Destinations**  
Execute `0-inbox/` filing deterministically inside `manage-vault`, folding `filing-hint` and `context` fields into note bodies before stripping inbox-only frontmatter, avoiding `0-inbox/archive/` shadow duplicates, and holding unresolved items in `0-inbox/`.  
[Feature Guide: Automate Deterministic Inbox Filing into Resolved PARA Destinations](features/f-03.02/feature.md)

**F-03.03: Archive Vault Projects and Notes into Canonical Archive Locations**  
Move finished or cancelled `Project` directories intact to `4-archives/<project-folder>/`, place archived notes and native `Source Record` companions flat in `4-archives/`, stamp provenance metadata, and support dated reactivation.  
[Feature Guide: Archive Vault Projects and Notes into Canonical Archive Locations](features/f-03.03/feature.md)

**F-03.04: Import Source Record Snapshots with Immutable Native Payloads**  
Place `.eml`, `.ics`, and meeting transcript `Source Record` snapshots into canonical `2-areas/` folders without altering native bytes, timestamps, or protocol identifiers.  
[Feature Guide: Import Source Record Snapshots with Immutable Native Payloads](features/f-03.04/feature.md)

### Group 04: PARA Vault Navigation, MOC Indexing & Validation

**F-04.01: Reconcile Vault Notes While Preserving Structured Work Records**  
Update prose knowledge notes using `Document Maturity` while preserving `daily-tasks` `RecordKind` work records (`Project`, `Milestone`, `Task`, `External Blocker`, `Daily Plan`) and `## Definition of Done` checklists intact.  
[Feature Guide: Reconcile Vault Notes While Preserving Structured Work Records](features/f-04.01/feature.md)

**F-04.02: Generate and Synchronize Area Maps of Content Automatically**  
Create, refresh, split (L0 `00-<area>-index.md` to L1 `01-<subtopic>-index.md` at 15+ related notes without L2 nesting or duplication), and prune Area and Resource Maps of Content while linking active `Project` indexes.  
[Feature Guide: Generate and Synchronize Area Maps of Content Automatically](features/f-04.02/feature.md)

**F-04.03: Validate Mandatory PARA Directories and SKOS Glossary Structure**  
Scaffold and verify mandatory lowercase `kebab-case` PARA folders, `people/` and `organization/` indexes, and `3-resources/glossary/` SKOS term tables via a deterministic CLI.  
[Feature Guide: Validate Mandatory PARA Directories and SKOS Glossary Structure](features/f-04.03/feature.md)

**F-04.04: Audit Vault Frontmatter Fields and Broken Internal Links**  
Inspect vault Markdown frontmatter for `RecordKind` `state` versus `Document Maturity` compliance, flag retired `task-state` keys with dry-run migration diffs, and report broken internal links or orphan notes.  
[Feature Guide: Audit Vault Frontmatter Fields and Broken Internal Links](features/f-04.04/feature.md)

### Group 05: Writing Voice Drafting & Profile Calibration

**F-05.01: Resolve Scoped Writing Voice Profiles with Shipped Baseline Fallback**  
Select one atomic `Writing Voice Profile` directory across explicit task pointers, `repo_root` overrides, `user_home` defaults, and the read-only shipped baseline without cross-scope file blending.  
[Feature Guide: Resolve Scoped Writing Voice Profiles with Shipped Baseline Fallback](features/f-05.01/feature.md)

**F-05.02: Enforce Deterministic Writing Style Rules Across Drafted Artifacts**  
Check drafted human-readable prose against layered `lint-rules.json` constraints (banning em-dashes, contrast formulas, clichés, and excessive adverbs) while masking frontmatter, code, and quotes.  
[Feature Guide: Enforce Deterministic Writing Style Rules Across Drafted Artifacts](features/f-05.02/feature.md)

**F-05.03: Scaffold Scoped Writing Voice Profiles with Repository Privacy Guards**  
Initialize and inspect `VOICE.md` profile directories with `.gitignore` privacy verification on repository scopes, structural section checks, and `.temp/` recovery snapshots before updates.  
[Feature Guide: Scaffold Scoped Writing Voice Profiles with Repository Privacy Guards](features/f-05.03/feature.md)

**F-05.04: Extract Candidate Writing Voice Rules from Approved Edit Diffs**  
Compare agent drafts against user-edited revisions (excluding verbatim quotes and `Source Record` payloads) to propose repeatable `VOICE.md` preferences and `lint-rules.json` patterns.  
[Feature Guide: Extract Candidate Writing Voice Rules from Approved Edit Diffs](features/f-05.04/feature.md)

### Group 06: Multi-Store Telemetry, Host Hooks & Feature-Path Observability

**F-06.01: Register Shared OpenTelemetry Configuration and Encrypted Collector Credentials**  
Register the shared `otel` configuration namespace and seal multi-store endpoints and credentials (`Langfuse`, `PostHog`, and `OTLP`) using AES-256-GCM encryption without plaintext secrets.  
[Feature Guide: Register Shared OpenTelemetry Configuration and Encrypted Collector Credentials](features/f-06.01/feature.md)

**F-06.02: Export Opt-In Session and Skill Spans via OpenTelemetry**  
Emit fail-open `Stop` and `SessionEnd` OTLP/HTTP trace spans attributing startup foundation delivery, skill routing, and deterministic validator outcomes to Langfuse when telemetry is enabled.  
[Feature Guide: Export Opt-In Session and Skill Spans via OpenTelemetry](features/f-06.02/feature.md)

**F-06.03: Export Feature-Path Events and Traces Across PostHog and Multi-Store Sinks**  
Fan out session traces and structured feature-path / workflow transition events simultaneously across **Langfuse** (for trace-based evaluations), **PostHog** (for app observability, **User Paths**, and **Funnels**), and custom OTLP collectors.  
[Feature Guide: Export Feature-Path Events and Traces Across PostHog and Multi-Store Sinks](features/f-06.03/feature.md)

**F-06.04: Configure Telemetry Hooks Across Supported AI Coding Hosts**  
Install and merge lifecycle telemetry hooks (`SessionStart`, `PostToolUse`, `Stop`, `SessionEnd`) and native OTel settings non-destructively across Antigravity, Claude Code, Codex, Cursor, and Hermes with `.temp/` backups and dry-run diffs.  
[Feature Guide: Configure Telemetry Hooks Across Supported AI Coding Hosts](features/f-06.04/feature.md)

**F-06.05: Verify Store Connectivity and Backfill Historical Agent Transcripts**  
Deliver the `agent-telemetry` skill and `Tab 4: Telemetry & Store Web Console` to test live Langfuse and PostHog delivery and discover plus export existing local host transcripts without duplicates via `Trace Export Watermark` ledgers.  
[Feature Guide: Verify Store Connectivity and Backfill Historical Agent Transcripts](features/f-06.05/feature.md)

### Group 07: Plugin Conformance & Host Smoke Verification

**F-07.01: Validate Plugin Packaging Conformance and Waza Trigger Precision**  
Verify Allowed-Set `docs/` hygiene, flat typed `references/` reachability, multi-host manifest synchronization, and positive and near-neighbor negative Waza trigger suites across all exported skills.  
[Feature Guide: Validate Plugin Packaging Conformance and Waza Trigger Precision](features/f-07.01/feature.md)

**F-07.02: Run Headless Host Startup Probes with Pinned Evaluation Receipts**  
Install staged distributions into isolated `.temp/` sandboxes, execute native host CLI startup and skill invocation probes (`H01` to `H03`), and emit fresh `Candidate SHA-256`-pinned receipts.  
[Feature Guide: Run Headless Host Startup Probes with Pinned Evaluation Receipts](features/f-07.02/feature.md)

### Group 08: Langfuse MCP Brokering & Debug-Grade Trace Export

**F-08.01: Broker Sealed Credentials to Official Langfuse MCP and CLI**  
Deliver the `Langfuse Auth Broker` (`otel_traces.py mcp-bridge` and `otel_traces.py langfuse-cli`) plus automatic and toggleable host MCP wiring (`langfuse` and `langfuse-docs` with optional `?toolsets=` filtering) using sealed `otel.json` credentials with zero plaintext secrets on disk.  
[Feature Guide: Broker Sealed Credentials to Official Langfuse MCP and CLI](features/f-08.01/feature.md)

**F-08.02: Delegate Upstream Langfuse Skill Installation and Prune Duplicate Projections**  
Delegate installation of `langfuse` and `migrate-to-langfuse` to upstream `npx skills add langfuse/skills` and MCP Bundled Skills while retaining full-package `APM` fallback and pruning duplicate host copies.  
[Feature Guide: Delegate Upstream Langfuse Skill Installation and Prune Duplicate Projections](features/f-08.02/feature.md)

**F-08.03: Export Debug-Grade Langfuse v4 Spans and Turn-Watermarked Backfills**  
Emit Langfuse v4 OTLP spans with real transcript timestamps, secret-redacted debug `input`/`output`, `gen_ai.*` model/token attributes, and `generation`/`agent`/`tool` observation types backed by per-turn `Trace Export Watermark` ledgers and sample-first backfill previews.  
[Feature Guide: Export Debug-Grade Langfuse v4 Spans and Turn-Watermarked Backfills](features/f-08.03/feature.md)

**F-08.04: Parse Antigravity Multi-Turn Transcripts and Emit Cross-Plugin ROI Spans**  
Segment Antigravity `transcript.jsonl` logs on `USER_INPUT`, `PLANNER_RESPONSE`, and `GENERIC` events into distinct per-turn traces and emit cross-plugin ROI attributes (`nav.category`, `factory.asset_kind`, `factory.asset_path`, `cli.outcome`, and `cited_rule_ids`) across Langfuse v4 OTLP spans.  
[Feature Guide: Parse Antigravity Multi-Turn Transcripts and Emit Cross-Plugin ROI Spans](features/f-08.04/feature.md)

### Group 09: Per-Plugin Lifecycle Hook Management Across Hosts

**F-09.01: Discover Plugin Lifecycle Hooks and Persist Per-Plugin Toggles**  
Auto-discover lifecycle hooks (`PreToolUse`, `SessionStart`, `Stop`, `SessionEnd`) across installed `Agent Package Manager (APM)` packages and host plugin folders, detect conflicting official host telemetry integrations, and persist layered per-plugin and per-hook toggles across `Global Scope` and `Project Scope`.  
[Feature Guide: Discover Plugin Lifecycle Hooks and Persist Per-Plugin Toggles](features/f-09.01/feature.md)

**F-09.02: Project Per-Plugin Hook Toggles Across Hosts with Lockfile Parity**  
Preview, apply, and roll back configured per-plugin and per-hook lifecycle toggles non-destructively across Antigravity, Claude Code, Codex, Cursor, and Hermes while refreshing `lock.json` SHA-256 host digests.  
[Feature Guide: Project Per-Plugin Hook Toggles Across Hosts with Lockfile Parity](features/f-09.02/feature.md)

**F-09.03: Operate Per-Plugin Hooks via Top-Level Web Tab and CLI**  
Expose a dedicated top-level **Hooks** tab (`/#hooks`) in the Local Web Console, a per-plugin **Hooks** section in the interactive Chat UI, and headless `apm.py hooks` `--json` subcommands with 1-to-1 parity.  
[Feature Guide: Operate Per-Plugin Hooks via Top-Level Web Tab and CLI](features/f-09.03/feature.md)
