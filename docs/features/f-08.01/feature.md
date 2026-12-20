---
id: F-08.01
group: "08"
status: completed
---

# F-08.01 Broker Sealed Credentials to Official Langfuse MCP and CLI

## Summary

Deliver the `Langfuse Auth Broker` (`otel_traces.py mcp-bridge` and `otel_traces.py langfuse-cli`) and automatic plus toggleable host MCP wiring (`langfuse` and `langfuse-docs` with optional `?toolsets=` filtering) so official Langfuse MCP tools and `@langfuse/cli` authenticate from sealed `otel.json` credentials with zero plaintext secrets in host files.

## User Need

Sealing Langfuse keys in `otel.json` previously left the official Langfuse MCP server and `@langfuse/cli` unable to read traces, manage prompts, or run evaluations unless users duplicated raw `sk-lf-...` tokens into plaintext host MCP configs and `.env` files.

## Conceptual Context

- [C-03: Multi-Store Telemetry Fan-Out, Host Hook Wiring & Transcript Backfill](../../concepts/c-03-opt-in-session-and-opentelemetry-telemetry.md): Bridges sealed `otel.json` keys in memory to official Langfuse MCP servers (with toggleable `langfuse-docs` and `?toolsets=`) and `@langfuse/cli` across coding hosts without plaintext tokens on disk.

## Scope

- Ship stateless Stdio-to-Streamable-HTTP bridge (`src/telemetry/langfuse_mcp_bridge.py` and `otel_traces.py mcp-bridge [--toolsets <csv>]`) forwarding JSON-RPC over HTTPS to `<baseUrl>/api/public/mcp` with `Authorization: Bearer <langfuse_secret_key>` resolved at request time from `~/.nyssa-ai/agent-skills/otel.json`.
- Ship sealed `@langfuse/cli` runner (`otel_traces.py langfuse-cli -- <args...>`) injecting `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`, and `LANGFUSE_HOST` strictly into child process memory.
- Automatically wire attributed `"langfuse"` and zero-auth `"langfuse-docs"` (`https://langfuse.com/api/mcp`) MCP server entries across selected hosts (`antigravity`, `claude-code`, `codex`, `cursor`) when configuring Langfuse, with explicit enable/disable toggles, `?toolsets=` filtering, and rollback backups under `~/.nyssa-ai/agent-skills/runtime/backups/telemetry-mcp/` (`src/telemetry/host_mcp.py`, Tab 4 Web Console, Chat UI, and CLI).
- Extend `otel_traces.py validate` to test both OTLP trace write (`/api/public/otel/v1/traces`) and Langfuse MCP read (`/api/public/mcp` `initialize`).

## Out of Scope

- Replacing or wrapping individual Langfuse MCP tools (upstream Langfuse MCP exposes its full native toolset directly).

## Inputs

- Sealed `otel.json` Langfuse keys, `config.json` `telemetry.langfuse` settings (`baseUrl`, `mcpEnabled`, `docsMcpEnabled`, `mcpToolsets`), and host selection lists.

## Outputs

- Non-destructively merged host MCP configuration files with zero plaintext tokens, `runtime/backups/telemetry-mcp/<op-id>/` snapshots, live Stdio-to-Streamable-HTTP JSON-RPC forwarding, and dual write/read `validate` diagnostics.

## Acceptance

- Configuring or wiring Langfuse registers `"langfuse"` (pointing to `otel_traces.py mcp-bridge`) and `"langfuse-docs"` across selected hosts while writing zero `sk-lf-` or `pk-lf-` substrings to host JSON/TOML files and preserving pre-existing user MCP servers.
- Toggling off `mcpEnabled` or `docsMcpEnabled` (or setting `mcpToolsets` such as `observations,prompts,evaluators`) prunes the disabled entry or appends `?toolsets=...` to the bridged MCP endpoint cleanly.
- `otel_traces.py validate --json` verifies HTTP 2xx on both Langfuse OTLP trace delivery and Langfuse MCP `initialize`.

## Dependencies

- `F-01.02`
- `F-06.01`
- `F-06.05`
