---
id: F-08.04
group: "08"
status: completed
---

# F-08.04 Parse Antigravity Multi-Turn Transcripts and Emit Cross-Plugin ROI Spans

## Summary

Segment Antigravity `transcript.jsonl` logs on `USER_INPUT`, `PLANNER_RESPONSE`, and `GENERIC` events into distinct per-turn traces and emit cross-plugin ROI attributes (`nav.category`, `factory.asset_kind`, `factory.asset_path`, `cli.outcome`, and `cited_rule_ids`) across Langfuse v4 OTLP spans.

## User Need

Multi-turn Antigravity sessions previously collapsed into a single `turn-1` bucket and lacked AST versus raw-scan navigation and rule-citation attributes after `product-factory` retired its duplicate telemetry hook. Engineers evaluating plugin ROI in Langfuse need accurate per-turn traces, `codegraph_explore` retriever classification, CLI outcome signals, and cited rule IDs from one unified `agent-telemetry` pipeline.

## Conceptual Context

- [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md): Segments Antigravity multi-turn JSONL sessions and attaches cross-plugin ROI attributes to Langfuse v4 OTLP spans.

## Scope

- Extend `parse_transcript_turns` (`src/telemetry/transcript_parser.py`) to recognize Antigravity `USER_INPUT` user boundaries, `PLANNER_RESPONSE` model turns (top-level `model`, `input_tokens`, `output_tokens`, `cache_read_input_tokens`, and nested `tool_calls`), and `GENERIC` tool result lines without appending raw-file phantom validator spans onto structured turns.
- Add `src/telemetry/roi_attributes.py` to unwrap lazy MCP calls (`call_mcp_tool` targeting `codegraph_explore`), classify `nav.category` (`ast_graph`, `raw_scan`, `other`), classify `factory.asset_kind` (`skill`, `reference`, `script`, `subagent`, `workspace`) and `factory.asset_path`, compute `cli.outcome` (`useful_plus` or `harmful_minus`), and extract `cited_rule_ids` from assistant responses.
- Emit `cited_rule_ids` and `gen_ai.usage.cache_read_input_tokens` on root turn spans and `nav.category`, `factory.asset_kind`, `factory.asset_path`, and `cli.outcome` on child `retriever` and `tool` spans in `src/telemetry/span_payload.py`.

## Out of Scope

- Running LLM-as-a-judge evaluations locally inside `agent-skills` (owned by external `Langfuse` workflows).

## Inputs

- Antigravity and multi-host JSONL session transcripts plus live `Stop` and `SessionEnd` hook payloads.

## Outputs

- Per-turn `ParsedTranscriptTurn` records (`turn-1`..`turn-N`) and OTLP trace batches enriched with `ast_graph` versus `raw_scan` navigation, asset kind, CLI outcome, and cited rule attributes.

## Acceptance

- A multi-turn Antigravity `transcript.jsonl` containing multiple `USER_INPUT` and `PLANNER_RESPONSE` records produces distinct `turn-1`..`turn-N` `ParsedTranscriptTurn` objects with non-colliding `traceId` digests and zero raw-prompt phantom validator spans.
- Invoking `codegraph_explore` (directly or through `call_mcp_tool`) emits a `retriever` child span carrying `nav.category = "ast_graph"`, while `read_file` and `run_command` emit `nav.category = "raw_scan"`.
- Assistant responses citing station or standard IDs (such as `R4`, `ARCH-FILE`, or `PY-ERR`) populate `cited_rule_ids` on the root OTLP span, and retried intermediate command errors do not mark a cleanly completed turn as failed.

## Dependencies

- `F-08.03`
