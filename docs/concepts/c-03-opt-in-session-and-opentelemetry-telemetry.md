---
id: C-03
kind: macro-flow
status: active
---

# C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill

## Summary

Helps users configure, verify, and operate privacy-first telemetry export across multiple external `Telemetry Sink` stores without acting as an evaluation runner. Telemetry defaults to off (`telemetry.enabled: false`), creating zero files or network traffic until enabled. Through `agent-telemetry` and **Tab 4 (Telemetry & Store Web Console)**, users seal credentials once in `~/.nyssa-ai/`, wire lifecycle hooks across Antigravity (`AGY`), Claude Code, OpenAI Codex, Cursor, and Hermes Agent, fan out eval-ready OTLP traces to **Langfuse** and feature-path / app-observability events to **PostHog** (plus custom OTLP collectors), verify live store ingestion, and backfill existing historical transcripts without duplicates.

## Core Model / Stages

- **Encrypted Multi-Sink Registry**: `~/.nyssa-ai/config-manifest.json` registers shared `otel` custody sealing credentials per sink (`Langfuse` Basic Auth key pairs, `PostHog` `phc_...` project API keys, and custom `OTLP/HTTP` headers) with FormatVersion 2 AES-256-GCM encryption.
- **Pluggable Fan-Out Sinks (`Langfuse`, `PostHog`, `OTLP/HTTP`)**:
  - **Langfuse Sink (Eval & Trace Store)**: Exports OTLP/HTTP trace spans (`/api/public/otel/v1/traces`) correlated by `session.id`, `langfuse.session.id`, and `turn_id` so conversations, skill invocations, and tool steps are ready for dataset and LLM-as-a-judge evaluations inside Langfuse.
  - **PostHog Sink (App Observability & Feature User Paths)**: Exports PostHog Batch/Capture events (`/batch/`) mapping skill activations, workflow transitions, and feature interactions (`distinct_id`, `$session_id`, `$feature_interaction`, ordered path properties, and `$ai_span` summaries) directly into PostHog **User Paths**, **Funnels**, and dashboards.
  - **Custom OTLP/HTTP Sinks**: Forwards standard OTLP trace payloads to additional collectors (Honeycomb, Arize Phoenix, Datadog, Grafana Tempo).
- **Non-Destructive Cross-Host Hook & Native OTel Installer**: Merges lifecycle hooks (`SessionStart`, `PostToolUse`, `Stop`, `SessionEnd`) and native host OTel settings into `~/.claude/settings.json`, `~/.codex/config.toml` and hooks, Antigravity `hooks.json`, Cursor `.cursor/hooks.json`, and Hermes plugin hooks with `.temp/` backups and dry-run unified diff previews.
- **Sealed `Langfuse Auth Broker` & Upstream Skill Delegation**: Wires an attributed stateless Stdio-to-Streamable-HTTP MCP bridge (`otel_traces.py mcp-bridge` targeting `<baseUrl>/api/public/mcp` with optional `?toolsets=` filtering) plus optional zero-auth `langfuse-docs` (`https://langfuse.com/api/mcp`) across coding hosts and provides an ephemeral `otel_traces.py langfuse-cli` runner using sealed `otel.json` credentials in memory. Delegates skill installation to upstream `npx skills add langfuse/skills` (preserving both `langfuse` and `migrate-to-langfuse` and honoring MCP Bundled Skills `io.modelcontextprotocol/skills`), falling back to `APM` only when `npx` is absent while pruning duplicate host copies.
- **Debug-Grade Langfuse v4 Spans, Live Connectivity Validation & Turn-Watermarked Backfill**: Emits real transcript timestamps, redacted user/assistant/tool `input` and `output`, tool exit codes and error excerpts, `gen_ai.*` model/token attributes, and Langfuse v4 observation types (`generation`, `agent`, `tool`). Sends diagnostic OTLP write and MCP read pings to confirm HTTP 2xx acceptance and backfills local host transcripts (AGY brain logs, Claude Code, Codex, Hermes) using per-turn `(session_id, turn_id)` digests in `<runtime_root>/usage/exported-ledger.json` (`Trace Export Watermark`) with sample-first preview support and active-session cutover protection.

## Invariants & Rules

- `agent-telemetry` never executes evaluations or hosts local analytics dashboards; it prepares and exports clean telemetry to external stores (`Langfuse`, `PostHog`, `OTLP`).
- When `telemetry.enabled` is `false` or unset (and no explicit user-invoked `validate` or `export` action runs), zero `usage/` directories, local log files, or outbound HTTP requests occur.
- Collector API keys and Basic Auth tokens never appear in tracked repository files, Web UI JSON responses, stdout hook responses, or unencrypted logs.
- Live hook exports fail open so network or sink errors never block an interactive coding turn, while interactive `Test Ping` (`validate`) surfaces exact HTTP status and auth repair guidance.
- Repeated backfill runs consult `<runtime_root>/usage/exported-ledger.json` so previously exported transcripts and events are never duplicated in Langfuse or PostHog.

## Participating Features

- [F-06.01: Register Shared OpenTelemetry Configuration and Encrypted Collector Credentials](../features/f-06.01/feature.md): Registers the shared `otel` namespace and seals per-sink endpoints and API keys using FormatVersion 2 AES-256-GCM encryption.
- [F-06.02: Export Opt-In Session and Skill Spans via OpenTelemetry](../features/f-06.02/feature.md): Emits fail-open `Stop` and `SessionEnd` OTLP/HTTP trace spans and local `<runtime_root>/usage/events.jsonl` receipts.
- [F-06.03: Export Feature-Path Events and Traces Across PostHog and Multi-Store Sinks](../features/f-06.03/feature.md): Fans out session spans and PostHog feature-path / `$ai_*` events across Langfuse, PostHog, and custom OTLP sinks simultaneously.
- [F-06.04: Configure Telemetry Hooks Across Supported AI Coding Hosts](../features/f-06.04/feature.md): Non-destructively wires and backs up telemetry hooks and native OTel settings across AGY, Claude Code, Codex, Cursor, and Hermes.
- [F-06.05: Verify Store Connectivity and Backfill Historical Agent Transcripts](../features/f-06.05/feature.md): Delivers the `agent-telemetry` skill, Tab 4 Web Console, live multi-store connectivity pings, and watermarked historical transcript backfill.
- [F-08.01: Broker Sealed Credentials to Official Langfuse MCP and CLI](../features/f-08.01/feature.md): Bridges sealed `otel.json` keys in memory to official Langfuse MCP servers (with toggleable `langfuse-docs` and `?toolsets=`) and `@langfuse/cli` across coding hosts without plaintext tokens on disk.
- [F-08.02: Delegate Upstream Langfuse Skill Installation and Prune Duplicate Projections](../features/f-08.02/feature.md): Delegates `langfuse` and `migrate-to-langfuse` installation to upstream `npx skills add langfuse/skills` and MCP Bundled Skills while pruning duplicate `APM` host projections.
- [F-08.03: Export Debug-Grade Langfuse v4 Spans and Turn-Watermarked Backfills](../features/f-08.03/feature.md): Emits true transcript timestamps, redacted debug `input`/`output`, `generation`/`agent`/`tool` observation types, and per-turn `(session_id, turn_id)` backfill watermarks with sample-first previews.
- [F-08.04: Parse Antigravity Multi-Turn Transcripts and Emit Cross-Plugin ROI Spans](../features/f-08.04/feature.md): Segments Antigravity multi-turn JSONL sessions and attaches cross-plugin ROI attributes (`nav.category`, `factory.asset_kind`, `cli.outcome`, `cited_rule_ids`) to Langfuse v4 OTLP spans.
- [F-09.01: Discover Plugin Lifecycle Hooks and Persist Per-Plugin Toggles](../features/f-09.01/feature.md): Detects active official host telemetry integrations so `telemetry-exporter` avoids double-exporting traces.
