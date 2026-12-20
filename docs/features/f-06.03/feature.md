---
id: F-06.03
group: "06"
status: completed
---

# F-06.03 Export Feature-Path Events and Traces Across PostHog and Multi-Store Sinks

## Summary

Fan out session traces and structured feature-path / workflow transition events simultaneously across **Langfuse** (for trace-based evaluations), **PostHog** (for app observability, **User Paths**, and **Funnels**), and custom OTLP collectors.

## User Need

Teams often use **Langfuse** to curate LLM/agent evaluation datasets while using **PostHog** for product observability, feature adoption, and tracing how users move across workflows and features; they need one pluggable multi-sink exporter that feeds both stores simultaneously without duplicate instrumentation.

## Conceptual Context

- [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md): Fans out session spans and PostHog feature-path / `$ai_*` events across Langfuse, PostHog, and custom OTLP sinks simultaneously.

## Use Cases

None yet.

## Scope

- Introduce a role-named multi-sink fan-out contract (`TelemetrySink` with `TelemetrySinkLangfuse`, `TelemetrySinkPosthog`, and `TelemetrySinkOtlpHttp`) inside `src/telemetry/`.
- **PostHog Feature-Path & App Observability Sink (`TelemetrySinkPosthog`)**:
  - Format and POST events to PostHog Cloud (`https://us.i.posthog.com/batch/` or `https://eu.i.posthog.com/batch/`) or self-hosted PostHog instances using sealed `phc_...` project API keys (`F-06.01`).
  - Emit structured feature-path and user-journey events (`skill_activated`, `workflow_step_entered`, `feature_action_completed`, `$feature_interaction`) populated with stable `distinct_id` (anonymized hash by default or configured user alias), `$session_id`, `$current_url` / logical path URI (`nyssa://<host>/<skill>/<workflow>`), previous step pointer, and outcome properties so PostHog **User Paths** and **Funnels** render multi-step journeys out of the box.
  - Optionally emit PostHog `$ai_trace` and `$ai_span` summary events when LLM analytics correlation is enabled.
- **Multi-Store Fan-Out Isolation**: Dispatch each turn or backfilled event across all enabled sinks independently so a failure or timeout on one store (such as a custom OTLP endpoint) never blocks delivery to healthy stores (such as Langfuse or PostHog).

## Out of Scope

- Running evaluations inside `agent-skills` or building custom web funnel visualizations (owned by Langfuse and PostHog).

## Inputs

- Normalized `SessionTurnSummary` and feature-path step observations, enabled `TelemetrySink` configurations from `F-06.01`, and anonymized/configured `distinct_id`.

## Outputs

- Per-sink export receipts recording HTTP delivery status, event/span counts, and fail-open diagnostics across Langfuse, PostHog, and custom OTLP stores.

## Acceptance

- Enabling both `Langfuse` and `PostHog` sinks dispatches OTLP trace spans to Langfuse `/api/public/otel/v1/traces` and PostHog `/batch/` user-path events (`distinct_id`, `$session_id`, `nyssa://<host>/<skill>/<workflow>`) from a single hook invocation.
- If one configured sink returns HTTP 503, the remaining enabled sinks still complete delivery and the hook still returns fail-open `{"decision": "allow"}`.
- All exported PostHog properties and OTLP attributes pass `redact_sensitive_text` with zero leaked API keys or raw `vault_root` note bodies.

## Dependencies

- `F-06.01`
- `F-06.02`
