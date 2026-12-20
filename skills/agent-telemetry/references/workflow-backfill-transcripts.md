# Workflow: Discover and Backfill Historical Agent Transcripts

> [!IMPORTANT] Scope Directive
> Governs read-only discovery and deduplicated backfill export of existing local Antigravity, Claude Code, Codex, Hermes, and runtime `usage/events.jsonl` transcripts using `Trace Export Watermark` ledgers. Does NOT own initial sink credential sealing or host hook installation (see [workflow-setup-stores-and-hooks.md](workflow-setup-stores-and-hooks.md)).

## Procedure

1. **Discover Local Transcripts (`discover`)**:
   - Run `python "<skill-dir>/scripts/otel_traces.py" discover --json`.
   - Review counts of `found`, `watermarked` (already exported), `pending`, and `matching_pending` (transcripts matching active `Capture Rules`, such as watched `product-factory` runs) across Antigravity brain logs, Claude projects, Codex sessions, Hermes sessions, and `runtime/usage/events.jsonl`.

2. **Dry-Run Backfill Preview (`export --dry-run`)**:
   - Run `python "<skill-dir>/scripts/otel_traces.py" export --dry-run --matching-only --json` (or `--all-transcripts` to bypass active `Capture Rules`) to confirm pending file count before network transmission.

3. **Execute Watermarked Backfill (`export`)**:
   - Run `python "<skill-dir>/scripts/otel_traces.py" export --matching-only --json` (when `Capture Rules` filter by plugin or error outcome, `export` filters to matching sessions by default unless `--all-transcripts` is passed).
   - Each transcript is parsed across installed plugins, scrubbed of bearer/API keys, tagged with `plugin:<name>` and `skill:<name>`, fanned out to configured stores, and watermarked by SHA-256 digest in `~/.nyssa-ai/agent-skills/runtime/usage/exported-ledger.json`.

## Verification

- [ ] Source transcript files retain identical SHA-256 byte hashes before and after `export`.
- [ ] `exported-ledger.json` records per-sink SHA-256 watermarks for every delivered transcript.
- [ ] Re-running `scripts/otel_traces.py export --json` immediately reports `"exported_files": 0` with zero duplicate network deliveries.
