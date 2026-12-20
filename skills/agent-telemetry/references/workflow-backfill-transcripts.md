# Workflow: Discover and Backfill Historical Agent Transcripts

> [!IMPORTANT] Scope Directive
> Governs read-only discovery and deduplicated backfill export of existing local Antigravity, Claude Code, Codex, Hermes, and runtime `usage/events.jsonl` transcripts using `Trace Export Watermark` ledgers. Does NOT own initial sink credential sealing or host hook installation (see [workflow-setup-stores-and-hooks.md](workflow-setup-stores-and-hooks.md)).

## Procedure

1. **Discover Local Transcripts (`discover`)**:
   - Run `python "<skill-dir>/scripts/otel_traces.py" discover --json`.
   - Review counts of `found`, `watermarked` (already exported), and `pending` transcripts across Antigravity brain logs, Claude projects, Codex sessions, Hermes sessions, and `runtime/usage/events.jsonl`.
2. **Dry-Run Backfill Preview (`export --dry-run`)**:
   - Run `python "<skill-dir>/scripts/otel_traces.py" export --dry-run --json` to confirm pending file count before network transmission.
3. **Execute Watermarked Backfill (`export`)**:
   - Run `python "<skill-dir>/scripts/otel_traces.py" export --json`.
   - Each transcript is parsed read-only, scrubbed of bearer/API keys, fanned out to configured stores (`Langfuse` OTLP spans + `PostHog` `/batch/` user-path steps), and watermarked by SHA-256 digest in `~/.nyssa-ai/agent-skills/runtime/usage/exported-ledger.json`.

## Verification

- [ ] Source transcript files retain identical SHA-256 byte hashes before and after `export`.
- [ ] `exported-ledger.json` records per-sink SHA-256 watermarks for every delivered transcript.
- [ ] Re-running `scripts/otel_traces.py export --json` immediately reports `"exported_files": 0` with zero duplicate network deliveries.
