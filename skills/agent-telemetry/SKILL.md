---
name: agent-telemetry
description: >-
  **ORCHESTRATOR SKILL**: Seal coding-harness telemetry keys (`otel.json`), broker sealed auth to the official Langfuse MCP server (`langfuse` + `langfuse-docs` + `?toolsets=`) and `@langfuse/cli`, delegate `langfuse/skills` installs without duplicates, wire host hooks and Capture Rules (`PostHog`, `Langfuse`, `OTLP`), and backfill transcripts with Langfuse v4 spans.
  USE FOR: "check telemetry status", "is Langfuse wired", "seal Langfuse or PostHog keys", "wire Langfuse MCP bridge", "dedupe Langfuse skills", "monitor product-factory", "target telemetry to watched plugins", "wire OpenTelemetry hooks", "test Langfuse or PostHog connection", "backfill agent transcripts".
  INVOKES: references/workflow-*.md, scripts/otel_traces.py.
  DO NOT USE FOR: app SDK tracing, trace/prompt/dataset queries, evals, Topics, dashboards, or vendor migrations (use official `langfuse` or `migrate-to-langfuse`), `agent-package-manager`, `manage-file-operations`, `manage-vault`, or `write-like-me`.
---

# Coding-Harness Telemetry & Sealed Langfuse Auth Broker (`agent-telemetry`)

> [!IMPORTANT] Scope Directive
> Multi-store coding-harness telemetry configurator, sealed `Langfuse Auth Broker` (`otel_traces.py mcp-bridge` and `otel_traces.py langfuse-cli`), `apm`-first `langfuse/skills` delegator, cross-host hook installer, interactive **Chat UI** (`otel_traces.py chat`, default on Linux), `Tab 4` (`Telemetry & Stores` in the Local Web Console on `127.0.0.1`), and turn-watermarked historical transcript backfill skill via [otel_traces.py](scripts/otel_traces.py). Hands off all Langfuse product, SDK, prompt, dataset, evaluation, dashboard, and error-analysis tasks to the official `langfuse` and `migrate-to-langfuse` skills.

## Triage Matrix

| User Intent | Workflow | Command |
| :--- | :--- | :--- |
| **Inspect sinks, MCP, hooks & rules (`<200ms`)** | [workflow-setup-stores-and-hooks.md](references/workflow-setup-stores-and-hooks.md) | `python "<skill-dir>/scripts/otel_traces.py" status` *(add `--json` for scripts)* |
| **Seal Langfuse, PostHog, or OTLP keys** | [workflow-setup-stores-and-hooks.md](references/workflow-setup-stores-and-hooks.md) | `python "<skill-dir>/scripts/otel_traces.py" configure-sink --sink langfuse --from-stdin --json` |
| **Configure Capture Rules (`when`, plugins)** | [workflow-setup-stores-and-hooks.md](references/workflow-setup-stores-and-hooks.md) | `python "<skill-dir>/scripts/otel_traces.py" configure-rules --when plugin-used --watch-plugins <pkg> --json` |
| **Wire or rollback sealed Langfuse MCP / hooks** | [workflow-setup-stores-and-hooks.md](references/workflow-setup-stores-and-hooks.md) | `python "<skill-dir>/scripts/otel_traces.py" mcp\|hooks inspect\|diff\|apply\|rollback --json` |
| **Install or dedupe `langfuse/skills` via `apm`** | [workflow-setup-stores-and-hooks.md](references/workflow-setup-stores-and-hooks.md) | `python "<skill-dir>/scripts/otel_traces.py" install-skills\|dedupe-skills --json` |
| **Test live OTLP write + Langfuse MCP read** | [workflow-setup-stores-and-hooks.md](references/workflow-setup-stores-and-hooks.md) | `python "<skill-dir>/scripts/otel_traces.py" validate --json` |
| **Discover or backfill historical transcripts** | [workflow-backfill-transcripts.md](references/workflow-backfill-transcripts.md) | `python "<skill-dir>/scripts/otel_traces.py" discover --json` / `export --sample 10 --matching-only --json` |
| **Run `@langfuse/cli` with sealed `otel.json`** | [workflow-setup-stores-and-hooks.md](references/workflow-setup-stores-and-hooks.md) | `python "<skill-dir>/scripts/otel_traces.py" langfuse-cli -- api observations list --limit 5 --json` |
| **Interactive Chat UI / Web Console (`#telemetry`)** | [workflow-setup-stores-and-hooks.md](references/workflow-setup-stores-and-hooks.md) | `python "<skill-dir>/scripts/otel_traces.py" chat` / `otel_traces.py web` *(never use `chat` for `status`)* |

## Invariants

1. **Enable Official Langfuse, Never Replace It**: Seal credentials, wire the stateless MCP bridge and hooks, export debug-grade OTLP spans, and delegate Langfuse queries, prompts, datasets, evals, and migrations to official `langfuse` and `migrate-to-langfuse`.
2. **Opt-In & Sealed Custody**: Telemetry defaults to disabled (`telemetry.enabled: false`). Keys seal via FormatVersion 2 AES-256-GCM in Global `~/.nyssa-ai/agent-skills/otel.json` and never appear in plaintext inside host configs.
3. **Read-Only Transcripts & Watermarks**: Scan transcripts read-only with secret redaction and per-turn `(session_id, turn_id)` watermarks in `~/.nyssa-ai/agent-skills/runtime/usage/exported-ledger.json`.

## Troubleshooting

- **HTTP 401 / 403 on `validate`**: Re-seal keys via `configure-sink`; the MCP bridge resolves updated `otel.json` keys live without restarting hosts.
- **Rollback host hook or MCP changes**: Run `scripts/otel_traces.py hooks rollback --op-id <id> --json` or `scripts/otel_traces.py mcp rollback --op-id <id> --json`.

## Verification

- [ ] `scripts/otel_traces.py status` runs in `<200ms` (without transcript scanning) and `validate --json` returns HTTP 2xx (`"passed": true`).
- [ ] Host hook and MCP files preserve pre-existing user entries and contain zero plaintext API keys.
- [ ] Historical transcript files remain byte-unchanged after `export`, and growing live transcripts export only newly appended turns.
