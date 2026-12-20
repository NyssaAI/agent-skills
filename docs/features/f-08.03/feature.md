---
id: F-08.03
group: "08"
status: completed
---

# F-08.03 Export Debug-Grade Langfuse v4 Spans and Turn-Watermarked Backfills

## Summary

Emit Langfuse v4 debug-grade OTLP spans with real transcript timestamps, secret-redacted `input`/`output`, `gen_ai.*` model/token attributes, and `generation`/`agent`/`tool` observation types, backed by per-turn `(session_id, turn_id)` `Trace Export Watermark` ledgers, active-session cutover protection, and sample-first backfill previews.

## User Need

Effective debugging and upstream `langfuse` workflows (`error-analysis`, `topics`, `setting-up-evals`, `cost-optimization`, and Agent Graph) require real timestamps, redacted prompt/tool `input`/`output`, tool exit codes and error excerpts, and specific observation types without re-exporting active growing `transcript.jsonl` files as duplicate observations.

## Conceptual Context

- [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md): Emits true transcript timestamps, redacted debug `input`/`output`, `generation`/`agent`/`tool` observation types, and per-turn `(session_id, turn_id)` backfill watermarks with sample-first previews.

## Scope

- Parse host JSONL transcripts (`src/telemetry/transcript_parser.py`) into structured turns preserving true ISO/epoch `startTimeUnixNano` and `endTimeUnixNano` timestamps, model names, token counts, subagent dispatches, and tool calls with exit statuses and redacted error excerpts.
- Upgrade `build_otlp_trace_payload` (`src/telemetry/span_payload.py`) with `capture_detail: "debug"` by default (and `"metadata-only"` option in `Capture Rules`), populating `langfuse.trace.name`, `langfuse.trace.input`, `langfuse.trace.output`, `langfuse.observation.type` (`generation`, `agent`, `tool`, `span`), `langfuse.observation.input`, `langfuse.observation.output`, `gen_ai.request.model`, and `gen_ai.usage.input_tokens` / `output_tokens` while scrubbing all secrets.
- Upgrade `Trace Export Watermark` (`src/telemetry/turn_watermark.py` and `src/telemetry/transcript_backfill.py`) to record per-turn `(session_id, turn_id)` digests per sink (backward-compatible with v1 file digests), skip active in-flight sessions or turns already exported by live `Stop` hooks, and support `--sample <N>` sample runs with Langfuse deep links and trace quota notices.

## Out of Scope

- Exporting unredacted API keys, bearer tokens, or files inside excluded `Capture Rules` paths.

## Inputs

- Host JSONL session transcripts, live `Stop` hook turn payloads, layered `Capture Rules` (`capture_detail`: `"debug"` or `"metadata-only"`), and optional `--sample <N>` flag.

## Outputs

- Langfuse v4 OTLP trace batches with rich `generation`/`agent`/`tool` child spans, redacted debug `input`/`output`, accurate nanosecond timestamps, and per-turn `exported-ledger.json` watermarks.

## Acceptance

- Exported Langfuse OTLP spans preserve original transcript start/end timestamps, populate redacted root and child `input`/`output` in `"debug"` mode (omitting raw prompt/tool bodies in `"metadata-only"` mode), and type subagents as `"agent"`, model responses as `"generation"`, and tool/CLI calls as `"tool"`.
- Appending a new turn to an already-backfilled `transcript.jsonl` exports only the newly appended turn (or skips active sessions covered by live hooks) rather than re-sending previously watermarked turns.
- Running `otel_traces.py export --sample 10 --json` exports at most 10 pending turns/sessions and returns a Langfuse project traces URL plus a quota billing reminder.

## Dependencies

- `F-06.02`
- `F-06.03`
- `F-06.05`
