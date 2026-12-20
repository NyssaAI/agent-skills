---
name: agent-telemetry
description: >-
  **ORCHESTRATOR SKILL**: Set up encrypted multi-store telemetry sinks (`Langfuse` for trace-based evaluations, `PostHog` for app observability and feature User Paths, and custom `OTLP/HTTP`), wire lifecycle hooks across Antigravity, Claude Code, Codex, Cursor, and Hermes, validate live store connectivity, and backfill existing local transcripts without duplicates.
  USE FOR: "set up Langfuse trace export", "configure PostHog user paths and app observability", "wire OpenTelemetry hooks in Claude/Codex/AGY", "test Langfuse or PostHog connection", "find and export existing agent transcripts", "open telemetry store console".
  INVOKES: references/workflow-*.md, scripts/otel_traces.py.
  DO NOT USE FOR: running LLM-as-a-judge or dataset evaluations inside this plugin (run evals inside Langfuse), installing general agent skill packages (`agent-package-manager`), moving files (`manage-file-operations`), organizing PARA vaults (`para-vault`), or drafting prose (`write-like-me`).
---

# Multi-Store Agent Telemetry & Host Hook Setup (`agent-telemetry`)

> [!IMPORTANT] Scope Directive
> Multi-store telemetry configurator, cross-host hook installer, live store connectivity verifier, `Tab 3` (`Telemetry & Stores` in the Local Web Console on `127.0.0.1`), and watermarked historical transcript backfill skill via [otel_traces.py](scripts/otel_traces.py). Exports eval-ready traces to **Langfuse** (with one-click install support for the official `langfuse/skills` companion skill) and feature user-path / funnel events to **PostHog** (plus custom `OTLP/HTTP` collectors). Does NOT execute evaluations inside `agent-skills` itself.

## Triage

- **Configure Langfuse / PostHog / OTLP sinks, wire host hooks, or test connectivity**: [workflow-setup-stores-and-hooks.md](references/workflow-setup-stores-and-hooks.md)
- **Discover and backfill existing local host transcripts (`Trace Export Watermark`)**: [workflow-backfill-transcripts.md](references/workflow-backfill-transcripts.md)
- **Launch `Tab 3: Telemetry & Stores` in browser (or headless status)**: `python "<skill-dir>/scripts/otel_traces.py" web` (or `status --json` for headless agent JSON)

## Invariants

1. **Export Only (Not an Evaluation Runner)**: `agent-telemetry` wires host hooks, verifies HTTP 2xx delivery, and exports session spans and feature user-path events so users run evaluations in **Langfuse** and path/funnel analytics in **PostHog**.
2. **Opt-In & Sealed Custody**: Telemetry defaults to disabled (`telemetry.enabled: false`). Store keys seal via FormatVersion 2 AES-256-GCM in Global `~/.nyssa-ai/agent-skills/otel.json` and never appear in plaintext inside host `settings.json`, `config.toml`, or `hooks.json` files.
3. **Read-Only Discovery & Zero-Duplicate Backfill**: Local transcripts are scanned read-only with strict secret redaction, recording per-sink SHA-256 digests in `~/.nyssa-ai/agent-skills/runtime/usage/exported-ledger.json`.

## Examples

- **One-paste Langfuse `.env` block**: `scripts/otel_traces.py configure-sink --sink langfuse --from-stdin --json` (accepts `LANGFUSE_SECRET_KEY`, `LANGFUSE_PUBLIC_KEY` as `pk-lf-...` or CUID `cmx...`, and `LANGFUSE_BASE_URL`)
- **Validate live delivery**: `scripts/otel_traces.py validate --json`
- **Backfill transcripts**: `scripts/otel_traces.py export --json`

## Troubleshooting

- **HTTP 401 / 403 on `validate`**: Re-seal keys via `configure-sink`; raw tokens are masked in error outputs.
- **Rollback host hook changes**: Run `scripts/otel_traces.py hooks rollback --op-id <op-id> --json`.

## Verification

- [ ] `scripts/otel_traces.py validate --json` returns HTTP 2xx (`"passed": true`) across all configured stores with zero secret exposure.
- [ ] Host hook configurations preserve pre-existing user hooks and contain zero plaintext API keys.
- [ ] Historical transcript files remain byte-unchanged after `export`, and a second `export` run emits `0` duplicate items.
