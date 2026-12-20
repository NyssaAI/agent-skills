---
name: agent-telemetry
description: >-
  **ORCHESTRATOR SKILL**: Configure encrypted multi-store telemetry (`Langfuse` eval traces, `PostHog` User Paths, and `OTLP/HTTP`), target specific plugins (such as `product-factory`) or error outcomes via Capture Rules, wire host hooks across Antigravity, Claude Code, Codex, Cursor, and Hermes, test connectivity, and backfill transcripts without duplicates.
  USE FOR: "set up Langfuse trace export", "configure PostHog user paths", "monitor product-factory or specific plugins", "target telemetry to errors or watched plugins", "wire OpenTelemetry hooks", "test Langfuse or PostHog connection", "find and export existing agent transcripts".
  INVOKES: references/workflow-*.md, scripts/otel_traces.py.
  DO NOT USE FOR: running evals inside this plugin (run evals in Langfuse), installing packages (`agent-package-manager`), moving files (`manage-file-operations`), PARA vaults (`para-vault`), or drafting prose (`write-like-me`).
---

# Multi-Store Agent Telemetry & Host Hook Setup (`agent-telemetry`)

> [!IMPORTANT] Scope Directive
> Multi-store telemetry configurator, cross-host hook installer, live store connectivity verifier, interactive **Chat UI** (`otel_traces.py chat`, default on Linux), `Tab 4` (`Telemetry & Stores` in the Local Web Console on `127.0.0.1`), and watermarked historical transcript backfill skill via [otel_traces.py](scripts/otel_traces.py). Exports eval-ready traces to **Langfuse** (with one-click install support for the official `langfuse/skills` companion skill) and feature user-path / funnel events to **PostHog** (plus custom `OTLP/HTTP` collectors). Does NOT execute evaluations inside `agent-skills` itself.

## Triage

- **Select Chat UI vs. Web UI first (Linux defaults to Chat UI)**: Run `python "<skill-dir>/scripts/otel_traces.py" chat --json` to inspect platform and store state. On **Linux**, default directly to the interactive **Chat UI** in conversation and offer the **Web UI** (`otel_traces.py web`) as an option; on Windows/macOS, offer both the **Web UI** (`otel_traces.py web` on `#telemetry`, ideal for pasting secrets privately in the browser) and the **Chat UI**.
- **Configure Langfuse / PostHog / OTLP sinks, wire host hooks, or test connectivity**: [workflow-setup-stores-and-hooks.md](references/workflow-setup-stores-and-hooks.md)
- **Discover and backfill existing local host transcripts (`Trace Export Watermark`)**: [workflow-backfill-transcripts.md](references/workflow-backfill-transcripts.md)
- **Headless Chat UI & status**: `python "<skill-dir>/scripts/otel_traces.py" chat` (Markdown Chat UI) or `status --json`

## Invariants

1. **Export Only (Not an Evaluation Runner)**: `agent-telemetry` wires host hooks, verifies HTTP 2xx delivery, and exports session spans and feature user-path events so users run evaluations in **Langfuse** and path/funnel analytics in **PostHog**.
2. **Opt-In & Sealed Custody**: Telemetry defaults to disabled (`telemetry.enabled: false`). Store keys seal via FormatVersion 2 AES-256-GCM in Global `~/.nyssa-ai/agent-skills/otel.json` and never appear in plaintext inside host `settings.json`, `config.toml`, or `hooks.json` files.
3. **Read-Only Discovery & Zero-Duplicate Backfill**: Local transcripts are scanned read-only with strict secret redaction, recording per-sink SHA-256 digests in `~/.nyssa-ai/agent-skills/runtime/usage/exported-ledger.json`.

## Examples

- **Target specific plugins (`Capture Rules`)**: `scripts/otel_traces.py configure-rules --when plugin-used --watch-plugins product-factory plugin-builder --json`
- **One-paste Langfuse `.env` block**: `scripts/otel_traces.py configure-sink --sink langfuse --from-stdin --json` (accepts `LANGFUSE_SECRET_KEY`, `LANGFUSE_PUBLIC_KEY` as `pk-lf-...` or CUID `cmx...`, and `LANGFUSE_BASE_URL`)
- **Validate live delivery**: `scripts/otel_traces.py validate --json`
- **Backfill matching transcripts**: `scripts/otel_traces.py export --matching-only --json`

## Troubleshooting

- **HTTP 401 / 403 on `validate`**: Re-seal keys via `configure-sink`; raw tokens are masked in error outputs.
- **Rollback host hook changes**: Run `scripts/otel_traces.py hooks rollback --op-id <op-id> --json`.

## Verification

- [ ] `scripts/otel_traces.py validate --json` returns HTTP 2xx (`"passed": true`) across all configured stores with zero secret exposure.
- [ ] Host hook configurations preserve pre-existing user hooks and contain zero plaintext API keys.
- [ ] Historical transcript files remain byte-unchanged after `export`, and a second `export` run emits `0` duplicate items.
