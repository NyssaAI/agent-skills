---
id: F-06.02
group: "06"
status: completed
---

# F-06.02 Export Opt-In Session and Skill Spans via OpenTelemetry

## Summary

Emit fail-open `Stop` and `SessionEnd` OTLP/HTTP trace spans attributing startup foundation delivery, skill routing, and deterministic validator outcomes to Langfuse when telemetry is enabled.

## User Need

Builders who opt into telemetry need live session and turn trace spans exported cleanly to Langfuse so conversations, consulted skills, and tool steps correlate under one session ready for downstream Langfuse evaluations.

## Conceptual Context

- [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md): Emits fail-open `Stop` and `SessionEnd` OTLP/HTTP trace spans and local `<runtime_root>/usage/events.jsonl` receipts.

## Use Cases

None yet.

## Scope

- Execute fail-open `Stop` and `SessionEnd` hook exports parsing turn transcripts to summarize active `agent-skills` invocations.
- Keep telemetry strictly opt-in (`telemetry.enabled === true`): emit zero local `usage/` folders, zero files, and zero network requests when disabled.
- Build standard OTLP/HTTP JSON trace payloads correlated by `session.id` and `langfuse.session.id`, recording active host name, `SessionStart` foundation status, consulted `SKILL.md` and `references/workflow-*.md` files, and deterministic validator outcomes.
- Deliver OTLP/HTTP POST requests using authenticated headers resolved by `F-06.01`, while appending local NDJSON receipts to `<runtime_root>/usage/events.jsonl`.

## Out of Scope

- Running evaluations inside `agent-skills` or exporting raw `vault_root` note bodies.

## Inputs

- Hook stdin payload (`session_id` / `conversationId`, `turn_id`, `transcript_path`, `cwd`), layered `telemetry.enabled` state, and resolved `F-06.01` collector connection.

## Outputs

- Authenticated OTLP/HTTP trace spans delivered to Langfuse (or configured OTLP collector) and appended `<runtime_root>/usage/events.jsonl` lines when opted in.
- Always-valid fail-open hook response (`{"decision": "allow"}`).

## Acceptance

- With `telemetry.enabled` unset or `false`, running lifecycle hooks creates zero directories under `<runtime_root>/usage/` and sends zero HTTP requests.
- With `telemetry.enabled === true`, turns appear under one correlated Langfuse session with redacted attributes, and simulated collector 401/500 timeouts fail open (`exit 0`).

## Dependencies

- `F-00.01`
- `F-06.01`
