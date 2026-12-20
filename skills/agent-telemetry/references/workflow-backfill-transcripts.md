# Workflow: Preview and Backfill Historical Agent Transcripts with Per-Turn Watermarks

> [!IMPORTANT] Scope Directive
> Governs read-only discovery, sample-first verification (`--sample 10`), and turn-watermarked debug-grade backfill export of local Antigravity, Claude Code, Codex, Hermes, and runtime `usage/events.jsonl` transcripts using `Trace Export Watermark` ledgers. Does NOT own initial sink credential sealing or MCP/hook installation (see [workflow-setup-stores-and-hooks.md](workflow-setup-stores-and-hooks.md)).

## Procedure

1. **Discover Local Transcripts & Quota Notice (`discover`)**:
   - Run `python "<skill-dir>/scripts/otel_traces.py" discover --json`.
   - Review counts of `found`, `watermarked`, `pending`, and `matching_pending` (transcripts matching active `Capture Rules`), and remind the user that backfilled history counts as new trace volume in Langfuse.

2. **Dry-Run & Sample-First Verification (`export --dry-run` / `--sample 10`)**:
   - Preview pending counts without network traffic: `python "<skill-dir>/scripts/otel_traces.py" export --dry-run --matching-only --json`.
   - For large backfills, run a 10-turn sample first (`python "<skill-dir>/scripts/otel_traces.py" export --sample 10 --matching-only --json`), inspect the returned `langfuse_traces_url` to confirm real timestamps, `generation`/`agent`/`tool` hierarchy, and redacted `input`/`output`, then proceed to the full run.

3. **Execute Per-Turn Watermarked Backfill (`export`)**:
   - Run `python "<skill-dir>/scripts/otel_traces.py" export --matching-only --skip-active-session <current-session-id> --json` (or omit `--skip-active-session` when running outside an active hook-traced chat).
   - Each turn is parsed with original timestamps, secret-redacted debug `input`/`output` (unless `capture_detail` is set to `metadata-only`), `gen_ai.*` model/token attributes, and Langfuse v4 observation types (`generation`, `agent`, `tool`), then recorded by `(host, session_id, turn_id)` digest in `~/.nyssa-ai/agent-skills/runtime/usage/exported-ledger.json` so growing `transcript.jsonl` files export only newly appended turns and never re-send previously watermarked spans.

## Verification

- [ ] Source transcript files retain identical SHA-256 byte hashes before and after `export`.
- [ ] `exported-ledger.json` (`schemaVersion: 2`) records per-turn watermarks (`exported_turns`) and completed file digests (`exported`) per sink.
- [ ] Re-running `scripts/otel_traces.py export --json` on unchanged transcripts emits `"exported_turns": 0`, and appending one turn to a transcript exports only that single new turn.
