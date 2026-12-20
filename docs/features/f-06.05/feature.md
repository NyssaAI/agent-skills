---
id: F-06.05
group: "06"
status: completed
---

# F-06.05 Verify Store Connectivity and Backfill Historical Agent Transcripts

## Summary

Deliver the `agent-telemetry` skill and `Tab 4: Telemetry & Store Web Console` to test live Langfuse and PostHog delivery and discover plus export existing local host transcripts without duplicates via `Trace Export Watermark` ledgers.

## User Need

After configuring Langfuse and PostHog, users need instant proof that both stores accept their credentials plus a way to discover and backfill weeks of existing local AGY, Claude Code, Codex, and Hermes session transcripts without double-exporting traces.

## Conceptual Context

- [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md): Delivers the `agent-telemetry` skill, Tab 4 Web Console, live multi-store connectivity pings, and watermarked historical transcript backfill.

## Use Cases

- [UC-06.05.01: Configure Langfuse and PostHog, Wire Host Hooks, and Backfill Transcripts in Telemetry Web Console](uc-06.05.01-configure-stores-hooks-and-backfill-in-telemetry-tui.md)

## Scope

- Ship top-level skill `skills/agent-telemetry/SKILL.md`, progressive workflow runbooks (`references/workflow-setup-stores-and-hooks.md` and `references/workflow-backfill-transcripts.md`), bundled CLI (`skills/agent-telemetry/scripts/otel_traces.py`), Waza trigger suite (`evals/waza/skills/agent-telemetry/`), and **Tab 4 (`Telemetry & Store Web Console`)** per [DESIGN.md](../../design/DESIGN.md).
- **Live Store Connectivity Ping (`validate` / `[T] Test Ping`)**: Send a clearly tagged diagnostic test span to Langfuse and a diagnostic `$feature_interaction` ping to PostHog (or `--dry-run` payload inspection), reporting HTTP status, latency, and actionable auth repair guidance without leaking secrets.
- **Read-Only Historical Transcript Discovery (`discover`)**: Scan local session stores across Antigravity (`~/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl`), Claude Code (`~/.claude/projects/**/*.jsonl`), OpenAI Codex (`~/.codex/sessions/**/*.jsonl`), Hermes Agent (`~/.hermes/`), and `<runtime_root>/usage/events.jsonl`, reporting found vs. already-watermarked vs. pending counts.
- **Watermarked Multi-Store Backfill (`export` / `[E] Export Pending`)**: Convert pending historical transcripts into secret-redacted Langfuse OTLP session/turn/tool spans and PostHog feature-path journeys, recording SHA-256 item digests per sink in `<runtime_root>/usage/exported-ledger.json` (`Trace Export Watermark`) so re-runs skip already-exported items automatically.

## Out of Scope

- Running evaluations on exported traces (performed inside Langfuse) or modifying raw host transcript files on disk.

## Inputs

- Loopback Web Console API requests (`/#telemetry`) or CLI flags (`configure-sink`, `validate`, `discover`, `export`, `hooks`, `--dry-run`, `--json`).

## Outputs

- Interactive `Tab 4` Web Console (or `--json` status), per-sink HTTP ping diagnostics, discovered transcript inventory, and watermarked multi-store export receipts in `<runtime_root>/usage/exported-ledger.json`.

## Acceptance

- Running `Test Ping` (`POST /api/telemetry/validate` or `otel_traces.py validate --json`) verifies HTTP 2xx acceptance independently for Langfuse and PostHog and reports clear repair guidance on HTTP 401/403 with zero secret exposure.
- Running `discover` and `export` twice across fixture AGY, Claude Code, Codex, and Hermes transcripts exports all pending sessions to enabled sinks on pass 1, records per-sink SHA-256 watermarks in `<runtime_root>/usage/exported-ledger.json`, and exports `0` duplicate spans or events on pass 2 while leaving source transcript bytes untouched.
- `Tab 4` renders masked `[SEALED]` badges and `<input type="password">` fields so raw secret tokens never appear in GET responses or page DOM text.

## Dependencies

- `F-00.04`
- `F-06.01`
- `F-06.03`
- `F-06.04`
