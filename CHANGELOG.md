# Changelog

## Unreleased

## 0.9.6 - Delta turn-revision span exports, events.jsonl rotation, duration clamping, installed version precedence, and lint_style.py attribution

- Track `turn_obs_counts` in `WatermarkLedger` (`src/telemetry/turn_watermark.py`) and forward `min_obs_index` through `hooks/otel-turn-exporter.py`, `src/telemetry/sinks.py`, and `src/telemetry/span_payload.py` so mid-turn revision re-exports emit only newly added child spans instead of re-sending every prior span from index `0`.
- Add `MAX_EVENTS_LOG_BYTES` (20 MB) rotation to `events.jsonl.1` in `src/telemetry/span_exporter.py`, align `span_count` with actual emitted spans, and skip OTLP `resourceSpans` export logs during `discover`/`export` in `src/telemetry/transcript_backfill.py`.
- Clamp zero/negative duration root and child spans to a minimum of `1 ms` in `src/telemetry/span_payload.py`, prefer installed plugin manifest versions over older workspace `repo_root` checkouts in `src/telemetry/version_metadata.py`, and rewrite mismatched leading plugin prefixes so `lint_style.py` is attributed to `agent-skills`.

## 0.9.5 - CodeGraph and script attribution, violation-only gate and Phase 4.1 Red test catches, asset link hygiene, and root turn token summary

- Attribute `CodeGraph`-only turns (`mcp__product-factory_codegraph__*` and `codegraph_explore`) and direct `product-factory` Python script invocations to `product-factory` across `src/telemetry/roi_attributes.py`, `src/telemetry/span_payload.py`, and `src/telemetry/version_metadata.py` so watched-plugin capture rules and runtime version tags fire consistently.
- Classify non-zero `standards_cli.py` violation-only audit exits and expected `factory-build` Phase 4.1 Red test failures as `useful_plus` quality catches rather than harness `ERROR` spans across `src/telemetry/job_attributes.py`, `src/telemetry/tool_observation_builder.py`, and `src/telemetry/span_payload.py`.
- Filter passive `SKILL.md` Triage Matrix Markdown links out of `active_workflows`, normalize POSIX, Windows, and `~`-prefixed script paths cleanly in `classify_asset` (`src/telemetry/roi_attributes.py`), and emit a non-billing `agent_skills.turn_total_tokens` summary attribute on root `AGENT` spans (`src/telemetry/span_payload.py`).

## 0.9.4 - Runtime span version and release baggage, exclusive cache usage, per-call generations, tool outputs, and revisioned watermarks

- Add `src/telemetry/version_metadata.py` to discover runtime plugin manifest versions and git HEAD SHAs across host installs, repo checkouts, and `apm.lock.yaml`, propagating `langfuse.version` (`<plugin>@<semver>`), sorted `langfuse.release`, `langfuse.trace.name`, and top-level `langfuse.trace.metadata.{telemetry_version,<plugin>_version,git_sha,host}` onto every exported OTLP span.
- Add `src/telemetry/model_usage.py` to normalize exclusive uncached and `cache_read_tokens` usage across Antigravity, Claude Code, and OpenAI/Codex into `langfuse.observation.usage_details`, canonicalize `gemini-4-*` and `gemini-helium-*` thinking-level suffixes into `langfuse.observation.model.parameters` so Langfuse built-in pricing matches automatically, and remove duplicate usage attributes from root `AGENT` spans.
- Add `src/telemetry/tool_observation_builder.py` and update `src/telemetry/transcript_parser.py` to emit per-call `GENERATION` spans (uncapped past 40 observations), pair Antigravity `source="MODEL"` `GENERIC` tool outputs in FIFO order with `Created At`/`Completed At` durations and non-zero exit `ERROR` status, unwrap pre-serialized JSON tool arguments (fixing `C:\\\\Users` double escaping), and guard clean zero-tool prose turns against false `ERROR` flags.
- Extend `src/telemetry/turn_watermark.py`, `src/telemetry/sinks.py`, and `hooks/otel-turn-exporter.py` with `turn_revisions` content-growth digests (preserving historical `turn-v2` watermarks), `"x-langfuse-ingestion-version": "4"`, and deterministic PostHog `uuid5` event IDs so mid-turn async wakeups upsert cleanly.

## 0.9.3 - Child-span telemetry tags, MCP error capture, plan admonition metrics, coding-job spans, and per-turn hook deduplication

- Propagate `langfuse.environment` and `langfuse.trace.tags` onto child OTLP spans in `src/telemetry/span_payload.py`, detect MCP and runtime step errors in `src/telemetry/transcript_parser.py`, and extract `codegraph.provider` and `codegraph.match_count` metadata.
- Add `src/telemetry/plan_attributes.py` to parse `plan-architect` and `plan-adversary` trailing JSON summaries into flat Langfuse attributes (`plan.*` and `admonition.{ids,version,followed,overridden,ignored,spontaneous,backfired}_count`).
- Add `src/telemetry/job_attributes.py` to classify `build_cli.py` and `standards_cli.py` shell commands into canonical `product-factory.build.*` and `product-factory.standards.*` spans with typed metrics extracted from CLI JSON stdout.
- Scope plugins, skills, workflows, observations, and error flags strictly per turn bucket in `transcript_parser.py` and deduplicate `Stop` + `SessionEnd` exports against `exported-ledger.json` in `hooks/otel-turn-exporter.py`.

## 0.9.2 - Fast 9-column APM inventory, unified search, 4-host native hook sync, and sub-300ms doctor and telemetry status

- Added `src/package_manager/machine_inventory.py`, `machine_inventory_render.py`, and `package_search.py` delivering a 2-block narrow 9-column `apm.py list` view (with `+dev` local checkout detection and `skills.sh`, `!npx`, `!git-url`, and `!local` provenance tags) plus unified `apm.py search` across cached APM marketplaces and `skills.sh` emitting Microsoft `apm install -g --skill` targets.
- Unified native per-plugin `hooks.json` and `hooks/hooks.json` projection across all four `apm-managed` hosts (`antigravity`, `claude-code`, `codex`, and `copilot`), snapshotting pristine bundles to `~/.nyssa-ai/packages/store/` before filtering, pruning duplicate managed hook entries from `~/.claude/settings.json` and `# apm-hooks:begin` from `~/.codex/config.toml`, and expanding `skill_discovery.py` plus `capture_rules.py` to cover all installed plugins and standalone `~/.agents/skills/` entries.
- Sped up `otel_traces.py status` (`include_backfill=False`) and `apm.py doctor` (`render_doctor_markdown`) from `56s` to `<300ms` with FormatVersion 2 `otel_config.py` Langfuse endpoint detection, native plugin hook inspection across cache and Copilot layouts, Microsoft `apm`-first `langfuse/skills` delegation, and zero-probe `SKILL.md` Triage Matrices for `agent-package-manager` and `agent-telemetry`.

## 0.9.1 - Consolidated Microsoft `apm` workflows, native marketplace-cache discovery, and canonical baseline deduplication

- Consolidated Microsoft Agent Package Manager (`apm` CLI) workflows into `agent-package-manager` (`references/workflow-microsoft-apm.md`, retiring duplicate `manage-apm` from `vps-operations`), correcting `apm deps list [-g]` and `apm marketplace` runbooks, codifying operational guardrails (`~/.apm/logs/scripts.log`, `sha256sum` config checks, bounded host scans, and `apm audit --strip` review), and centering `"apm"` agent preferences in `.nyssa-ai/agent-skills/config.json` (with read-only legacy fallback).
- Added `src/package_manager/host_inventory.py` and wired Claude Code (`installed_plugins.json` + `cache/<mkt>/<pkg>/<ver>` + `local/`) and Codex (`local/` + `cache/<mkt>/<pkg>/<ver>`) marketplace-cache discovery across `doctor.py`, `resolver.py` (also fixing multi-host row collection in `list_packages`), `skill_toggles.py`, and `hook_discovery.py`.
- Updated `rules/nyssa-baseline.md` deduplication in `host_merger.py` and `host_inventory.py` to keep `agent-skills` as the canonical keeper across sibling plugins.

## 0.9.0 - `file-triage` skill, democratized `manage-vault` schema, golden-record evals, universal baseline, and release packing

- Added the **`file-triage`** skill (`skills/file-triage/`, `src/file_triage/`, `scripts/triage_files.py`) for schema-driven classification and hash-verified routing from `roles.inbox` and external drop folders (`Downloads`, `Desktop`), with move-by-default (`--copy` optional), dry-run GFM summary tables, raw `.eml`/`.ics` byte preservation, automatic MOC sync, and clean handoff from `manage-vault` (retiring `workflow-file.md` and `rule-classification.md` while preserving `validate_vault.py file-inbox` as a thin delegate).
- Renamed `para-vault` (`src/para_vault/`) to **`manage-vault`** (`src/manage_vault/`), democratizing `Vault Scope` (`vault_root`) as the user's primary user-files location backed by a declarative spanning-tree **Vault Folder Schema** (`vault-schema.schema.json`, `preset-para.json`, `preset-standard.json`) with universal lowercase `kebab-case` folders (`VAULT-FOLDER-CASE` warning + link-safe `fix-case`), `YYYY.MM.DD-<slug>` time-bound topic preference, universal MOCs (`moc` default `true`), universal archiving (`roles.archives`), and universal Ubiquitous Language glossary (`roles.glossary`, retiring "SKOS" terminology).
- Registered shared `vaults` namespace (`~/.nyssa-ai/shared/vaults.json` envelope with 4-layer precedence `CLI` > `Project` > `Global` > `shipped preset`) in `config-manifest.json` while preserving `configurationDirectory` and `lockTimeoutMs`, upgraded `chat_renderer.py` to organized GFM Markdown tables, pruned zombie `skills/para-vault/` host projections, and renamed `FiveRootFinding` to `ScopeFinding`.
- Aligned repository structure with Layouts `#3` through `#6`: folded `docs/tech-stack.md` runtime constraints into `docs/product.md`, retired root `GEMINI.md` and `tessl.json`, added root `pyproject.toml` and `.waza.yaml`, synchronized `evals/plugin_checks.py` allowlists, and routed test sandboxes into `.temp/tests/`.
- Adopted the byte-identical universal `rules/nyssa-baseline.md` (replacing `rules/file-management.md`), trimmed root `AGENTS.md` to a `<= 5`-line static pointer, synced `evals/waza_runner.py` and `evals/grade_golden.py`, added `summary` to `evals/report.py`, and authored seeded `behavior.yaml` + golden-record fixtures across all six exported skills.
- Added deterministic `scripts/assemble.py pack --release-check` archiving (`.tgz`/`.zip` in `.temp/dist/archives/`), pinned Waza CLI + golden self-test + Ruff CI gates in `.github/workflows/validate.yml`, and fail-closed GitHub Release + marketplace dispatch in `.github/workflows/release-marketplace.yml`.

## 0.8.3 - Per-plugin lifecycle hook toggles (`/#hooks` + `apm.py hooks`) and Antigravity multi-turn ROI spans

- Added per-plugin and per-hook lifecycle hook discovery, conflict detection, non-destructive cross-host projection, and top-level **Hooks** Web/Chat/CLI management (`src/package_manager/hook_discovery.py`, `hook_toggles.py`, `hook_projector.py`, `src/setup_doctor/web_hooks_api.py`, `web_hooks_js.py`, `apm.py hooks`, and `/#hooks` across Antigravity, Claude Code, Codex, Cursor, and Hermes with `lock.json` SHA-256 parity; `Group 09`: `F-09.01` to `F-09.03`).
- Extended `src/telemetry/transcript_parser.py`, `src/telemetry/roi_attributes.py`, and `src/telemetry/span_payload.py` (`F-08.04`) to segment Antigravity `USER_INPUT`, `PLANNER_RESPONSE`, and `GENERIC` events into distinct per-turn traces and emit cross-plugin ROI attributes (`nav.category`, `factory.asset_kind`, `factory.asset_path`, `cli.outcome`, and `cited_rule_ids`) across Langfuse v4 OTLP spans.

## 0.8.2 - Sealed Langfuse Auth Broker, upstream `langfuse/skills` delegation, and debug-grade Langfuse v4 spans

- Added the stateless **`Langfuse Auth Broker`** (`src/telemetry/langfuse_mcp_bridge.py`, `src/telemetry/host_mcp.py`, `otel_traces.py mcp-bridge`, `otel_traces.py langfuse-cli`, and `otel_traces.py mcp`) to forward Streamable HTTP MCP requests (`<baseUrl>/api/public/mcp` with optional `?toolsets=` filtering) and `@langfuse/cli` commands using `langfuse_secret_key` unsealed in memory from `~/.nyssa-ai/agent-skills/otel.json`, automatically wiring attributed `langfuse` and zero-auth `langfuse-docs` (`https://langfuse.com/api/mcp`) entries across installed hosts with UI/CLI toggles, dual OTLP + MCP `validate` checks, rollback backups, and zero plaintext keys on disk.
- Delegated companion skill installation (`src/telemetry/langfuse_companion.py`, `otel_traces.py install-skills` / `dedupe-skills`, and `COMPANION-DUPLICATE-SKILL` checks in `src/host_doctor/doctor.py`) to upstream `npx skills add langfuse/skills` (preserving both `langfuse` and `migrate-to-langfuse`), honoring MCP Bundled Skills (`io.modelcontextprotocol/skills`), retaining full-package `APM` projection strictly as an offline fallback, backing up and pruning duplicate `APM` host projections, and sharpening `skills/agent-telemetry/SKILL.md` routing handoffs to official `langfuse` and `migrate-to-langfuse`.
- Upgraded transcript extraction, Langfuse v4 OTLP trace serialization, and `Trace Export Watermark` backfill (`src/telemetry/transcript_parser.py`, `src/telemetry/turn_watermark.py`, `src/telemetry/span_payload.py`, `src/telemetry/transcript_backfill.py`, and `hooks/otel-turn-exporter.py`) to preserve original transcript timestamps, emit secret-redacted debug `input`/`output`, `gen_ai.*` model/token attributes, and `generation`/`agent`/`tool` observation types (`capture_detail: "debug"` default with `"metadata-only"` option in `Capture Rules`), watermark individual `(host, session_id, turn_id)` turns so growing live transcripts never re-send duplicate observations, and support `--sample <N>` sample previews with Langfuse deep links and trace volume notices (`Group 08`: `F-08.01` to `F-08.03`, `Phase 08`: `DP-08.01` to `DP-08.03`).

## 0.8.1 - Admin Portal UI theme, Linux-default Chat UI, cross-plugin Capture Rules, and skill-toggle startup hardening

- Restyled the 4-tab Local Loopback Web Console (`src/setup_doctor/web_styles.py`, `web_script.py`, `web_client_js.py`, `web_telemetry_js.py`, `docs/design/DESIGN.md`) to match the `nyssa-ai-site` Admin Portal (`Style 2: GitHub Primer Zinc + Nyssa Red #cc0000`) with flash-free light and dark mode switching (`ThemeToggle`) and inline `nyssa-mark.svg` header lockup and favicon.
- Added the conversational **Chat UI** (`apm.py chat` and `otel_traces.py chat` via `src/setup_doctor/chat_renderer.py` and `skills/agent-package-manager/references/workflow-chat-ui.md`), defaulting to Chat UI on Linux while offering the Local Web Console (`--web`) as an option across all platforms.
- Added cross-plugin transcript detection and situation-based **Capture Rules** (`src/telemetry/capture_rules.py`, `span_payload.py`, `otel-turn-exporter.py`, `transcript_backfill.py`, and `Tab 4: Telemetry & Stores`) to auto-discover installed plugins across coding hosts, filter live and backfilled exports by watched plugins (such as `product-factory` or `plugin-builder`), trigger outcomes (`plugin-used`, `errors-only`, `all-turns`), and excluded paths, deduplicate turn exports, and pre-tag Langfuse traces with `plugin:<name>`, `skill:<name>`, `repo:<name>`, and `status:ok|error`.
- Hardened `hooks/session-start.py` and `harness-adapters/hermes/plugin.py` so disabling `write-like-me` or `manage-file-operations` skips pruned optional rules cleanly without failing startup, achieved 100% 1-hop reference reachability across all 5 `SKILL.md` files (`375/375` `scripts/validate.py` checks), added PR `concurrency:` guarding to `.github/workflows/validate.yml`, and recorded the 10-dimension review at `docs/plans/2026.12.20-agent-skills-refinement.md`.

## 0.8.0 - Three-Scope model, Local Loopback Web Console, zero-token skill toggles, `agent-package-manager`, `agent-telemetry`, and PARA automation

- Simplified user-facing storage and configuration to the **Three-Scope Model (`Global`, `Project`, `Vault`)**, keeping mutable `runtime/` logs, backups, and watermarks in Global `~/.nyssa-ai/agent-skills/runtime/` by default while preserving read-only `plugin_root` protection and zero `.nyssa-ai/` files inside `vault_root`.
- Added the zero-dependency Python **Local Loopback Web Console** (`src/setup_doctor/web_server.py`, `web_styles.py`, `web_client_js.py`, `web_script.py`, `directory_picker.py`) bound strictly to `127.0.0.1:<ephemeral-port>` with ephemeral `X-Nyssa-Token` CSRF protection, High-DPI native directory picker with headless browser fallback, and full `--json` CLI parity across four tabs: `Tab 1: Skills`, `Tab 2: Home & Doctor`, `Tab 3: Guided Setup`, and `Tab 4: Telemetry & Stores`.
- Added **zero-token selective skill toggles** (`src/package_manager/skill_toggles.py` and `apm.py skills`) backed by canonical snapshots in `~/.nyssa-ai/packages/store/`, pruning disabled `skills/<name>/` trees and owned companion rules (`rules/writing-voice.md`) across coding hosts while refreshing `lock.json` SHA-256 digests so `Doctor` reports zero drift.
- Added the `agent-package-manager` (`APM`) skill (`skills/agent-package-manager/`, `src/package_manager/`) for SHA-256 `lock.json`-verified installation, `<owner>/<repo>` shorthand and `--skill <name>` single-skill extraction from multi-skill repositories (such as `langfuse/skills`), pinning, non-destructive host merging, tamper detection, scaffolding, and catalog publishing across Antigravity, Claude Code, Codex, Cursor, OpenClaw, and Hermes.
- Added the `agent-telemetry` skill (`skills/agent-telemetry/`, `src/telemetry/`, `hooks/otel-turn-exporter.py`) for FormatVersion 2 AES-256-GCM credential sealing, one-paste Langfuse `.env` and key-dialog import (supporting both `pk-lf-...` and CUID `cmx...` public keys), one-click official `langfuse/skills` companion installation, multi-store fan-out (`Langfuse` OTLP eval traces, `PostHog` `/batch/` app observability and feature User Paths, and custom `OTLP/HTTP`), non-destructive cross-host hook wiring, live connectivity pings, and deduplicated historical transcript backfill (`Trace Export Watermark`).
- Extended `para-vault` (`src/para_vault/` and `scripts/validate_vault.py`) with deterministic `file-inbox`, `archive` / `reactivate` (`4-archives/<project>/` bundles, flat archived notes, and `<stem>-<ext>-archive-metadata.md` `Source Record` companions), and automatic L0/L1 `sync-mocs` indexing, plus hash-verified `file_ops.py` path-qualified wikilink and URL-decoded link repair and `write-like-me` profile/edit-diff CLIs.

## 0.7.9 - Mandatory `3-resources/glossary/` and SKOS glossary validation

- Added mandatory `3-resources/glossary/` directory (`glossary.md` master table + optional flat `<term-slug>.md` atomic term notes), dedicated `skills/para-vault/references/guide-glossary.md` (covering synonym classes `aliases` vs. `avoid-synonyms`, homonym disambiguation, and SKOS relationships), and deterministic glossary validation in `src/para_vault/glossary_rules.py`.

## 0.7.8 - Mandatory lowercase kebab-case PARA subdirs and deterministic vault validator

- Standardized mandatory lowercase `kebab-case` PARA vault subdirectories in `para-vault` (`2-areas/`: `calendar/`, `daily-plans/`, `decisions/`, `email/`, `meetings/`; `3-resources/`: `goals/`, `organization/`, `people/`, `rules/`, `templates/`) with wikilink-safe naming conventions (`YYYY.MM.DD-<slug>/YYYY.MM.DD-<slug>-notes.md` & `-transcript.<ext>`, `email/YYYY.MM.DD/YYYY.MM.DD-email-summary.md` & `-thread.md`, `calendar/we-YYYY.MM.DD/we-YYYY.MM.DD-calendar-summary.md` & `YYYY.MM.DD-<slug>-event.md`, `decisions/YYYY.MM.DD-<decision-slug>.md`, `people/00-people-index.md` + `<first-last>.md` + optional `<first-last>/`, hierarchical `organization/` linking to `people/`, and multi-format `templates/<kind>-template.<ext>`).
- Added deterministic stdlib-only PARA vault validator and scaffolder in `src/para_vault/` (`vault_finding.py`, `vault_report.py`, `vault_config.py`, `validator.py`) and co-located CLI wrapper `skills/para-vault/scripts/validate_vault.py` (`validate` / `init`), with unit tests in `test/unit/test_para_vault_validator.py`.

## 0.7.7 - Unified `VOICE.md`, independent `para-vault` with `0-inbox/` & MOC workflow, and lean `SKILL.md` budgets

- Consolidated `Writing Voice Profile` into a single `VOICE.md` (+ optional `lint-rules.json` and `examples/`), retiring `STYLE.md` across `skills/write-like-me/`, `assets/default-profile/`, `src/writing_voice/config.py`, `docs/GLOSSARY.md`, `README.md`, and tests; added thesis-first paragraphs, 3–5 item bulleted lists, numbered process lists, and `Tasks:` indented `[ ]` task lists to the default profile, and broadened `write-like-me` + `rules/writing-voice.md` to apply whenever writing any human-readable artifact for a person to read.
- Decoupled `para-vault` from `daily-tasks`, added explicit `0-inbox/` staging/placement and default `3-resources/` collections (`company-context/`, `goals/`, `people/`, `rules/`, `technical-reference/`, `templates/`, plus optional domain collections), added dedicated `references/workflow-mocs.md` for creating, curating, splitting, and pruning MOCs, tightened all 5 `guide-*.md` references (51%–65% reduction), and fixed all remaining stale untyped references.
- Trimmed `skills/manage-file-operations/SKILL.md` (`500/500` tokens, 3 optimal reference modules) and `skills/para-vault/SKILL.md` (`498/500` tokens, `INVOKES:` routing) so both pass `waza check` as ready for submission, and removed retired `"code-map"` from `evals/plugin_checks.py` `ALLOWED_DOCS_DIRECTORIES`.

## 0.7.6 - `plugin-builder` v0.5.0 conformance remediation and Waza trigger restoration

- Flattened retired `skills/para-vault/workflows/` and `skills/write-like-me/workflows/` into typed `references/workflow-*.md`, relocated `skills/manage-file-operations/core.md` to `skills/manage-file-operations/references/foundation-file-management.md`, and prefixed all reference documents with canonical `foundation-`, `workflow-`, `rule-`, and `guide-` prefixes across `skills/`, `scripts/assemble.py`, `hooks/session-start.py`, `harness-adapters/hermes/plugin.py`, and tests.
- Converted all 21 skill-escaping Markdown links to inline code references so every skill directory is self-contained, updated `skills/write-like-me/SKILL.md` to invoke bundled `<skill-dir>/scripts/lint_style.py`, and added explicit `USE FOR:` / `DO NOT USE FOR:` routing markers to all three `SKILL.md` frontmatter descriptions.
- Restored the 30 single-`TestCase` Waza trigger suites under `evals/waza/skills/{manage-file-operations,para-vault,write-like-me}/`, aligned Tessl scenarios under `evals/scenarios/tessl/`, removed fail-open `|| true` from `.github/workflows/release-marketplace.yml`, and recorded the 10-dimension architectural review at `docs/plans/2026.12.01-agent-skills-refinement.md`.

## 0.7.5 - Default `Writing Voice Profile`, deterministic style checker, and Tessl evaluation scenarios

- Shipped a read-only baseline `Writing Voice Profile` fallback bundle under `skills/write-like-me/assets/default-profile/` (`VOICE.md`, `STYLE.md`, and `lint-rules.json`), used automatically when neither an explicit profile pointer, a `repo_root` override (`<repo_root>/.nyssa-ai/agent-skills/writing-voice/`), nor a `user_home` profile (`~/.nyssa-ai/agent-skills/writing-voice/`) exists.
- Added a deterministic, configurable writing-voice style checker in `src/writing_voice/` (`lint_finding.py`, `lint_report.py`, `config.py`, `linter.py`) and co-located `skills/write-like-me/scripts/lint_style.py` for Tessl bundle execution, flagging configured hard errors (`no-em-dash`, `no-like-x-but-with-y`, `banned-terms` such as `load-bearing`) and configurable warnings (`max-adverbs-per-paragraph` defaulting to $>2$ `-ly` adverbs per paragraph, plus custom regex patterns) layered across shipped defaults, `user_home`, and `repo_root`.
- Migrated all 5 `evals/tessl/writing-voice/configuration-scopes/*/criteria.json` rubrics to Tessl's `weighted_checklist` schema, added two new Tessl scenarios under `evals/tessl/writing-voice/style-lint/` (`default-style-email` and `custom-rules-memo`), and retired the redundant `evals/waza/` mock trigger suite in favor of the 38-scenario Tessl evaluation suite and Python unit/behavioral tests.
- Addressed Tessl skill quality review findings across `write-like-me`, `para-vault`, and `manage-file-operations` by linking all bundled `references/` and `assets/` directly from each `SKILL.md` Triage Matrix, adding inline execution step summaries, and tightening negative trigger boundaries against third-party house-style copy editing and in-place typo fixes.

## 0.7.4 - Cross-plugin 11-host adapters, 30 Waza tasks, runtime_root & telemetry, Apache-2.0, routing, and validator parity

- Aligned 11-host `harness-adapter` packaging in `scripts/assemble.py` and `evals/plugin_checks.py`, adding root Antigravity `hooks.json`, keeping `.tessl-plugin/plugin.json` and `gemini-extension.json` synchronized with `plugin.json`, projecting unified `author`, `homepage`, `repository`, `license`, and `keywords` metadata across `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, and `.cursor-plugin/plugin.json`, and removing duplicate `SKILL.md` `metadata.version` frontmatter.
- Retired dead Codex `openai.yaml` files (`harness-adapters/codex/` and `skills/*/agents/openai.yaml`) in favor of `.codex-plugin/plugin.json` and standard `SKILL.md` discovery.
- Replaced multi-entry Waza list YAML files with 30 single-`TestCase` Waza trigger task specs (`evals/waza/skills/{manage-file-operations,para-vault,write-like-me}/tasks/*.yaml`) validated by `evals/plugin_checks.py` and `waza run`.
- Hardened CI validation (`.github/workflows/validate.yml`) and `evals/report.py` release/report gates against stale or missing evaluation receipts while keeping raw runs isolated under `.temp/evals/`.
- Implemented 4-step `runtime_root` precedence (`--runtime-root` -> `NYSSA_RUNTIME_ROOT` -> `<persona_cwd>/.nyssa-ai/agent-skills/runtime/` -> layered `config.json` `runtimeRoot` / `repo_root` / `user_home` defaults), layered `.nyssa-ai/agent-skills/config.json` loading (`user_home` -> `repo_root`), and opt-in usage telemetry (`telemetry.enabled === true` writing `<runtime_root>/usage/events.jsonl`) in `hooks/session-start.py`.
- Clarified reciprocal cross-plugin and sibling routing boundaries across `para-vault`, `manage-file-operations`, `write-like-me`, and `daily-tasks` (routing candidate action-item capture, live planning sessions, check-ins, and structured work-record mutations to `daily-tasks` without hand-authoring unaccepted task records during general note filing or `Source Record` imports).
- Migrated the public repository license from `MIT` to `Apache-2.0` (`LICENSE`, `plugin.json`, host manifests, and `README.md`) and added this tracked `CHANGELOG.md`.
- Added canonical `scripts/validate.py` CLI entrypoint (with zero-dependency stdlib YAML fallback), domain-specific `## Verification` checklists across all 7 `para-vault` and `write-like-me` workflow runbooks, and `plugin-builder` validator parity rules in `evals/plugin_checks.py` (top-level directory/file allowlist, `.gitattributes` LF enforcement, `docs/` Allowed-Set lockdown, `test/` directory isolation, `Scope Directive` + `## Verification` gates, and machine-local path leak bans).

## 0.7.3 - Cross-plugin Ubiquitous Language, `para-vault` work-record alignment, and staged `harness-adapters`

- Adopted the canonical 5-root Ubiquitous Language (`user_home`, `repo_root`, `vault_root`, `runtime_root`, `plugin_root`) in `docs/GLOSSARY.md`, eliminated self-loaded `.agents/` and `.hermes/` trees from `repo_root`, and moved staged host bundles (`portable`, `antigravity`, `hermes`) to `.temp/dist/` via `scripts/assemble.py`.
- Aligned `para-vault` workflows and schemas with `daily-tasks` structured work records (`RecordKind`: `project`, `milestone`, `task`, `blocker`, `daily-plan` governed by `state` and `## Definition of Done`, keeping `document-maturity` scoped to prose notes and banning `.nyssa-ai/` inside `vault_root`).
- Standardized `Writing Voice Profile` storage under `.nyssa-ai/agent-skills/writing-voice/` (`user_home` and `repo_root` atomic bundle precedence without automatic `.nyssaai`/`.nyssa` probing) and relocated raw evaluation outputs to `.temp/evals/` with durable ledger summaries under `evals/reports/`.

## 0.7.2 - Marketplace release dispatch and evaluation runner sync

- Added automated GitHub Actions marketplace release dispatch (`.github/workflows/release-marketplace.yml`) and synchronized `0.7.2` manifest and assembly versions across host bundles and `evals/LATEST.md`.

## 0.7.1 - Cross-platform evaluation digest normalization and host manifest sync

- Normalized CRLF/LF line endings in `evals/run.py` and `evals/report.py` verifier and evidence SHA-256 digest checks for cross-platform Windows/Linux parity.
- Added tag-triggered marketplace dispatch groundwork and synchronized host manifests and `evals/LATEST.md` to `0.7.1`.

## 0.7.0 - Facade skill consolidation and Waza trigger evaluation suites

- Consolidated granular leaf skills into three cohesive skills (`manage-file-operations`, `para-vault`, and `write-like-me`) with progressive `workflows/` and `references/`.
- Added Waza trigger evaluation suites under `evals/waza/skills/` and refreshed assembled host distributions for `0.7.0`.

## 0.6.4 - Scoped `Writing Voice Profile` precedence and provenance gates

- Added deterministic explicit -> project (`repo_root`) -> user (`user_home`) `Writing Voice Profile` bundle selection, scoped write/privacy protections, and independently reviewed configuration and activation evaluation cases (`SC01`–`SC05`, `AC01`–`AC04`) with critical provenance gates.

## 0.6.3 - Project-level writing voice profiles and `write-like-me` skill

- Introduced the `write-like-me` skill, always-on `rules/writing-voice.md` convention, and Tessl/frozen evaluation suites (`WV01`–`WV06`) for personal writing voice emulation, calibration, and profile maintenance.

## 0.6.2 - Single canonical working copy during inbox filing

- Updated `para-vault` inbox filing rules and evaluation cases so filing from `0-inbox/` retains one canonical working copy at its resolved PARA destination without creating redundant `0-inbox/archive/` shadow duplicates.

## 0.6.1 - Focused vault workflows, template maturity, and multi-host adapters

- Separated `document-maturity` from operational task state, defined `template` maturity independently of generated outputs, moved `plugin-builder` out of the public `agent-skills` catalog, and added Cursor/Grok Bot and Hermes host adapter packaging alongside cross-platform hash normalization.

## 0.1.0 - Initial `agent-skills` catalog and deterministic evaluation harness

- Initial public release of `agent-skills` with foundational file-management and PARA vault skills, Claude/Codex/Gemini/Antigravity host metadata, and the 24-case deterministic filesystem and PARA evaluation suite (`evals/`).
