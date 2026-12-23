# Workflow: Seal Multi-Store Sinks, Broker Official Langfuse MCP/Skills, and Wire Host Hooks

> [!IMPORTANT] Scope Directive
> Governs sealing `Langfuse`, `PostHog`, and custom `OTLP/HTTP` credentials, auto-wiring the sealed `Langfuse Auth Broker` (`langfuse` and `langfuse-docs` MCP entries with optional `?toolsets=`), delegating official `langfuse/skills` installation without duplicates, wiring host lifecycle hooks, and verifying live OTLP + MCP connectivity. Does NOT own historical transcript backfill (see [workflow-backfill-transcripts.md](workflow-backfill-transcripts.md)) or running evaluations/dashboards inside Langfuse (hand off to official `langfuse`).

## Procedure

0. **Select Chat UI vs. Web UI (Linux Defaults to Chat UI)**:
   - On **Linux**, default to the conversational **Chat UI** (`python "<skill-dir>/scripts/otel_traces.py" chat`) and offer the **Web UI** (`otel_traces.py web`) as an option. On Windows and macOS, offer both the **Web UI** (recommended when pasting API secret keys privately outside chat history) and the **Chat UI**.
1. **Seal Store Credentials & Auto-Wire Sealed Langfuse MCP (`configure-sink`)**:
   - **Langfuse** (seals keys in `~/.nyssa-ai/agent-skills/otel.json` and automatically wires the stateless `otel_traces.py mcp-bridge` + `langfuse-docs` MCP across installed coding hosts with zero plaintext keys on disk):
     `python "<skill-dir>/scripts/otel_traces.py" configure-sink --sink langfuse --from-stdin --json`
     - Optional MCP toggles and toolset filter: pass `--no-mcp` to skip wiring `langfuse` MCP, `--no-docs-mcp` to skip `https://langfuse.com/api/mcp`, or `--mcp-toolsets observations,prompts,evaluators` to scope `tools/list` via `?toolsets=`.
     - Explicit MCP inspection, dry-run diff, or rollback: `python "<skill-dir>/scripts/otel_traces.py" mcp inspect|diff|apply|rollback [--toolsets <csv>] [--op-id <id>] --json`.
   - **PostHog** (app observability, **User Paths**, **Funnels**, and `$ai_span` summaries):
     `python "<skill-dir>/scripts/otel_traces.py" configure-sink --sink posthog --url https://us.i.posthog.com --api-key <phc_...> --json`
   - **Custom OTLP/HTTP**:
     `python "<skill-dir>/scripts/otel_traces.py" configure-sink --sink otlp --url <https://collector/v1/traces> --api-key "<Bearer ...>" --json`
2. **Delegate Official `langfuse/skills` Installation & Prune Duplicates (`install-skills` / `dedupe-skills`)**:
   - Run `python "<skill-dir>/scripts/otel_traces.py" install-skills --json` (or click **Install Official Langfuse Skills** in `Tab 4`).
   - This delegates primarily to Microsoft `apm` (`apm install -g langfuse/skills --skill langfuse --skill migrate-to-langfuse`, keeping both skills locked in `~/.apm/apm.yml` and synced across `apm-managed` hosts), falls back to `npx --yes skills add langfuse/skills` or full-package `APM` install only when `apm` is unavailable, honors MCP Bundled Skills on supporting hosts, and backs up plus prunes any duplicate `APM` host projections.
   - To prune duplicate copies without reinstalling: `python "<skill-dir>/scripts/otel_traces.py" dedupe-skills --json`.
3. **Preview and Wire Host Telemetry Hooks & Capture Rules (`hooks` & `configure-rules`)**:
   - Preview non-destructive unified diffs first: `python "<skill-dir>/scripts/otel_traces.py" hooks diff --json`
   - Apply hooks across Antigravity, Claude Code, Codex, Cursor, and Hermes: `python "<skill-dir>/scripts/otel_traces.py" hooks apply --json`
   - Configure situation targeting and debug detail (`--capture-detail debug` default for redacted `input`/`output`, timestamps, and `generation`/`agent`/`tool` spans, or `metadata-only` to omit prompt/tool bodies):
     `python "<skill-dir>/scripts/otel_traces.py" configure-rules --when plugin-used --capture-detail debug --watch-plugins product-factory plugin-builder --json`
4. **Verify Live Write + Read Delivery (`validate`) & Hand Off to Official `langfuse`**:
   - Run `python "<skill-dir>/scripts/otel_traces.py" validate --json` to confirm HTTP 2xx on both OTLP trace delivery (`/api/public/otel/v1/traces`) and Langfuse MCP `initialize` (`/api/public/mcp`).
   - When querying via CLI fallback without shell env vars, run `python "<skill-dir>/scripts/otel_traces.py" langfuse-cli -- api observations list --limit 5 --json`.
   - Hand off follow-up Langfuse workflows (error analysis, evaluation setup, Topics, prompt management, dashboards) to the official `langfuse` skill.

## Verification

- [ ] `~/.nyssa-ai/agent-skills/otel.json` seals credentials with FormatVersion 2 encryption and zero plaintext tokens in host hook or MCP config files.
- [ ] `scripts/otel_traces.py status --json` reports `has_duplicates: false` for `companion_skills.langfuse` and active `langfuse_mcp` wiring across selected hosts.
- [ ] `scripts/otel_traces.py validate --json` passes with HTTP 2xx across both OTLP write and `langfuse-mcp` read checks.
