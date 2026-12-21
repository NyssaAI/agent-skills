---
name: agent-telemetry
description: >-
  **ORCHESTRATOR SKILL**: Seal coding-harness telemetry keys (`otel.json`), broker sealed auth to the official Langfuse MCP server (`langfuse` + `langfuse-docs` + `?toolsets=`) and `@langfuse/cli`, delegate `langfuse/skills` installs without duplicates, wire host hooks and Capture Rules (`PostHog`, `Langfuse`, `OTLP`), and backfill local transcripts with debug-grade Langfuse v4 spans.
  USE FOR: "seal Langfuse or PostHog keys", "wire Langfuse MCP bridge", "dedupe Langfuse skills", "monitor product-factory", "target telemetry to errors or watched plugins", "wire OpenTelemetry hooks", "test Langfuse or PostHog connection", "backfill agent transcripts".
  INVOKES: references/workflow-*.md, scripts/otel_traces.py.
  DO NOT USE FOR: app SDK tracing, trace/prompt/dataset queries, evals, error analysis, Topics, dashboards, or vendor migrations (use official `langfuse` or `migrate-to-langfuse`), `agent-package-manager`, `manage-file-operations`, `manage-vault`, or `write-like-me`.
---

# Coding-Harness Telemetry & Sealed Langfuse Auth Broker (`agent-telemetry`)

> [!IMPORTANT] Scope Directive
> Multi-store coding-harness telemetry configurator, sealed `Langfuse Auth Broker` (`otel_traces.py mcp-bridge` and `otel_traces.py langfuse-cli`), upstream `langfuse/skills` delegator, cross-host hook installer, interactive **Chat UI** (`otel_traces.py chat`, default on Linux), `Tab 4` (`Telemetry & Stores` in the Local Web Console on `127.0.0.1`), and turn-watermarked historical transcript backfill skill via [otel_traces.py](scripts/otel_traces.py). Exports debug-grade Langfuse v4 OTLP spans (`generation`, `agent`, `tool`, real timestamps, redacted `input`/`output`, `gen_ai.*`) and PostHog User Paths while handing off all Langfuse product, SDK, prompt, dataset, evaluation, dashboard, and error-analysis tasks to the official `langfuse` and `migrate-to-langfuse` skills.

## Triage

- **Select Chat UI vs. Web UI first (Linux defaults to Chat UI)**: Run `python "<skill-dir>/scripts/otel_traces.py" chat --json` to inspect platform, sealed MCP broker, companion skill channels, and store state. On **Linux**, default to the interactive **Chat UI** and offer the **Web UI** (`otel_traces.py web`); on Windows/macOS, offer both the **Web UI** (`otel_traces.py web` on `#telemetry`, ideal for pasting secrets privately in the browser) and the **Chat UI**.
- **Seal store keys, auto-wire sealed Langfuse & Docs MCP, delegate `langfuse/skills`, or wire host hooks**: [workflow-setup-stores-and-hooks.md](references/workflow-setup-stores-and-hooks.md)
- **Preview (`--sample 10`) and backfill local harness transcripts via per-turn `Trace Export Watermark`**: [workflow-backfill-transcripts.md](references/workflow-backfill-transcripts.md)
- **Run `@langfuse/cli` using sealed `otel.json` keys**: `python "<skill-dir>/scripts/otel_traces.py" langfuse-cli -- api observations list --limit 5 --json`

## Invariants

1. **Enable Official Langfuse, Never Replace It**: `agent-telemetry` seals credentials, wires the stateless MCP bridge and coding-harness hooks, exports debug-grade OTLP spans, and delegates application instrumentation, trace querying, prompts, datasets, evaluations, Topics, dashboards, and vendor migrations to official `langfuse` and `migrate-to-langfuse`.
2. **Opt-In & Sealed Custody**: Telemetry defaults to disabled (`telemetry.enabled: false`). Store keys seal via FormatVersion 2 AES-256-GCM in Global `~/.nyssa-ai/agent-skills/otel.json` and never appear in plaintext inside host `mcp_config.json`, `.claude.json`, `settings.json`, `config.toml`, or `hooks.json` files.
3. **Debug-Grade Redacted Spans & Per-Turn Watermarks**: Local transcripts are scanned read-only with strict secret redaction, preserving real timestamps, `generation`/`agent`/`tool` observation types, and per-turn `(session_id, turn_id)` watermarks in `~/.nyssa-ai/agent-skills/runtime/usage/exported-ledger.json`.

## Examples

- **Seal Langfuse `.env` block & auto-wire sealed MCP + Docs MCP**: `scripts/otel_traces.py configure-sink --sink langfuse --from-stdin --mcp-toolsets observations,prompts,evaluators --json`
- **Sync official `langfuse` + `migrate-to-langfuse` skills & prune duplicates**: `scripts/otel_traces.py install-skills --json` (or `dedupe-skills --json`)
- **Target specific plugins (`Capture Rules`, debug vs. metadata-only)**: `scripts/otel_traces.py configure-rules --when plugin-used --capture-detail debug --watch-plugins product-factory plugin-builder --json`
- **Validate OTLP write + Langfuse MCP read**: `scripts/otel_traces.py validate --json`
- **Sample-first backfill**: `scripts/otel_traces.py export --sample 10 --matching-only --json`

## Troubleshooting

- **HTTP 401 / 403 on `validate`**: Re-seal keys via `configure-sink`; the MCP bridge resolves updated `otel.json` keys live without restarting hosts.
- **Duplicate `langfuse` skill loaded in prompt**: Run `scripts/otel_traces.py dedupe-skills --json` to back up and prune redundant `APM` copies when `~/.agents/skills/langfuse` or MCP Bundled Skills is active.
- **Rollback host hook or MCP changes**: Run `scripts/otel_traces.py hooks rollback --op-id <id> --json` or `scripts/otel_traces.py mcp rollback --op-id <id> --json`.

## Verification

- [ ] `scripts/otel_traces.py validate --json` returns HTTP 2xx (`"passed": true`) across both OTLP trace delivery and Langfuse MCP `initialize` with zero secret exposure.
- [ ] Host hook and MCP configuration files preserve pre-existing user entries and contain zero plaintext API keys.
- [ ] Historical transcript files remain byte-unchanged after `export`, and growing live transcripts export only newly appended turns with zero duplicate re-sends.
