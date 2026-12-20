---
id: F-06.01
group: "06"
status: completed
---

# F-06.01 Register Shared OpenTelemetry Configuration and Encrypted Collector Credentials

## Summary

Register the shared `otel` configuration namespace and seal multi-store endpoints and credentials (`Langfuse`, `PostHog`, and `OTLP`) using AES-256-GCM encryption without plaintext secrets.

## User Need

Operators routing session traces and feature-path telemetry from `agent-skills` and sibling tools into Langfuse, PostHog, or an OTLP collector need one shared, encrypted credential store in `user_home` rather than scattered plaintext tokens.

## Conceptual Context

- [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md): Registers the shared `otel` namespace and seals per-sink endpoints and API keys using FormatVersion 2 AES-256-GCM encryption.

## Use Cases

None yet.

## Scope

- Register `applicationName: "agent-skills"` with shared `otel` namespace access in `~/.nyssa-ai/config-manifest.json`, interoperable with `nyssa-ai-configuration` and `product-factory`.
- Seal sensitive store credentials (Langfuse public/secret key pairs, PostHog `phc_...` project keys, and `OTEL_EXPORTER_OTLP_HEADERS`) using FormatVersion 2 AES-256-GCM encryption (with stdlib HMAC-SHA256 fallback).
- Resolve collector endpoints and headers at runtime from explicit environment overrides first, falling back to the encrypted shared `otel` namespace store.
- Provide a masked `status` inspection helper verifying sink configuration and header presence without exposing secret values.

## Out of Scope

- Executing LLM-as-a-judge or dataset evaluations (evaluations run externally inside Langfuse).
- Hosting local OTLP collectors, Langfuse servers, or PostHog instances.

## Inputs

- `user_home` path, target `Telemetry Sink` endpoints, and store authentication keys or headers.

## Outputs

- Updated `~/.nyssa-ai/config-manifest.json` and FormatVersion 2 encrypted `otel` credential entries.
- Resolved runtime sink connection settings with secrets redacted from all diagnostic outputs.

## Acceptance

- Store credentials persisted via registration are stored encrypted on disk with zero plaintext secret tokens in `~/.nyssa-ai/` JSON files, `repo_root`, TUI screens, or terminal output.
- Runtime resolution builds valid `Authorization: Basic <base64(pk:sk)>` headers for Langfuse and masked project-key bindings for additional sinks.

## Dependencies

- `F-00.01`
