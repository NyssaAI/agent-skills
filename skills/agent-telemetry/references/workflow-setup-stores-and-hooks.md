# Workflow: Configure Multi-Store Sinks, Wire Host Hooks, and Validate Connectivity

> [!IMPORTANT] Scope Directive
> Governs sealing `Langfuse`, `PostHog`, and custom `OTLP/HTTP` credentials, non-destructively wiring lifecycle hooks across Antigravity, Claude Code, Codex, Cursor, and Hermes, and verifying live store connectivity. Does NOT own historical transcript discovery or backfill (see [workflow-backfill-transcripts.md](workflow-backfill-transcripts.md)).

## Procedure

0. **Select Chat UI vs. Web UI (Linux Defaults to Chat UI)**:
   - On **Linux**, default directly to the conversational **Chat UI** (`python "<skill-dir>/scripts/otel_traces.py" chat`) and offer the **Web UI** (`otel_traces.py web`) as an option. On Windows and macOS, offer both the **Web UI** (recommended when pasting API secret keys privately outside chat history) and the **Chat UI**.
1. **Seal Store Credentials (`configure-sink`)**:
   - **Langfuse** (OTLP trace store for running evaluations in Langfuse; accepts one-paste `.env` snippets via `--env-block` or `--from-stdin`, supporting both `pk-lf-...` and CUID `cmx...` public keys):
     `python "<skill-dir>/scripts/otel_traces.py" configure-sink --sink langfuse --from-stdin --json`
     (or explicit flags `--url https://us.cloud.langfuse.com --public-key <pk-lf-... or cmx...> --secret-key <sk-lf-...>`)
   - **Optional Official Langfuse Companion Skill** (for querying exported traces, managing prompts, and running evals in Langfuse):
     Install globally across hosts via `APM` (`apm.py install langfuse/skills --skill langfuse --json` or the **Install Official Langfuse Skill** button in the Web Console), or per-project via `npx skills add langfuse/skills --skill "langfuse"`.
   - **PostHog** (app observability, **User Paths**, **Funnels**, and `$ai_span` summaries):
     `python "<skill-dir>/scripts/otel_traces.py" configure-sink --sink posthog --url https://us.i.posthog.com --api-key <phc_...> --json`
   - **Custom OTLP/HTTP**:
     `python "<skill-dir>/scripts/otel_traces.py" configure-sink --sink otlp --url <https://collector/v1/traces> --api-key "<Bearer ...>" --json`
2. **Preview and Wire Host Telemetry Hooks (`hooks`)**:
   - Preview non-destructive unified diffs first: `python "<skill-dir>/scripts/otel_traces.py" hooks diff --json`
   - Apply hooks across Antigravity, Claude Code, Codex, Cursor, and Hermes (creating a restorable backup under `~/.nyssa-ai/agent-skills/runtime/backups/telemetry-hooks/<op-id>/`):
     `python "<skill-dir>/scripts/otel_traces.py" hooks apply --json`
3. **Configure Situation-Based Capture Rules (`configure-rules`)**:
   - Target specific installed plugins (such as `product-factory` or `plugin-builder`), trigger modes (`plugin-used`, `errors-only`, or `all-turns`), and excluded paths so idle coding turns stay silent:
     `python "<skill-dir>/scripts/otel_traces.py" configure-rules --when plugin-used --watch-plugins product-factory plugin-builder --exclude-paths <vault-or-client-dir> --json`
   - Pass `--scope project` to write a repo-specific override into `<repo_root>/.nyssa-ai/agent-skills/config.json` without changing Global rules.

4. **Verify Live Store Delivery (`validate`)**:
   - Run `python "<skill-dir>/scripts/otel_traces.py" validate --json` to confirm HTTP 2xx acceptance and latency on every enabled store.

## Verification

- [ ] `~/.nyssa-ai/agent-skills/otel.json` seals credentials with FormatVersion 2 encryption and zero plaintext tokens in host config files.
- [ ] `scripts/otel_traces.py hooks inspect --json` confirms wired hosts while preserving unrelated user hooks.
- [ ] `scripts/otel_traces.py validate --json` passes with HTTP 2xx across all enabled stores.
