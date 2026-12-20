---
{
  "product": "Product",
  "tokens": {
    "colors": {
      "canvasDefaultLight": "#ffffff",
      "canvasSubtleLight": "#f4f4f5",
      "fgDefaultLight": "#18181b",
      "fgMutedLight": "#52525b",
      "borderDefaultLight": "#d4d4d8",
      "canvasDefaultDark": "#09090b",
      "canvasSubtleDark": "#18181b",
      "fgDefaultDark": "#fafafa",
      "fgMutedDark": "#a1a1aa",
      "borderDefaultDark": "#27272a",
      "accentEmphasis": "#cc0000",
      "accentEmphasisHoverLight": "#a30000",
      "accentEmphasisHoverDark": "#e60000",
      "statusHealthy": "#16a34a",
      "statusWarning": "#ea580c",
      "statusError": "#cc0000"
    },
    "typography": {
      "body": "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif",
      "heading": "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif",
      "mono": "JetBrains Mono, Cascadia Mono, SF Mono, Consolas, monospace",
      "scale": {
        "pageTitle": "1.1875rem/1.5rem 650",
        "cardTitle": "0.9375rem/1.4rem 600",
        "body": "0.875rem/1.5rem 400",
        "monoDetail": "0.78125rem/1.35rem 400"
      }
    },
    "spacing": {
      "containerMaxWidthPx": 1200,
      "gridGapPx": 20,
      "cardPaddingPx": 22,
      "sectionGapPx": 24
    },
    "radii": {
      "card": "8px",
      "control": "4px",
      "pill": "9999px"
    },
    "motion": {
      "transitionFast": "150ms cubic-bezier(0.16, 1, 0.3, 1)",
      "reducedMotionMedia": "@media (prefers-reduced-motion: reduce)"
    }
  }
}
---

# NyssaAI Agent Skills Admin Web Console & Agent Chat Design System

## 1. Design Philosophy, Brand Alignment & Dual-Interface Choice

`agent-skills` gives every user the explicit choice between configuring in **Agent Chat** (conversational Q&A backed by `--json` CLIs) or in the **Local Web Console** (`127.0.0.1`), styled directly after the `nyssa-ai-site` Admin Portal (`Style 2: GitHub Primer Zinc + Nyssa Red #cc0000` with light/dark `ThemeToggle` and `nyssa-mark.svg`):

1. **Platform-Aware Dual Interface (Chat UI + Local Web Console)**: Linux defaults to the interactive **Chat UI** (`apm.py chat` / `otel_traces.py chat`) while offering the **Local Web Console** (`--web`); desktop platforms offer both surfaces backed by one Python state engine and `~/.nyssa-ai/agent-skills/config.json`.
2. **Light & Dark Mode (`nyssa-ai-site` Parity)**: Flash-free `<head>` theme initialization reads `localStorage.getItem('theme')` with `prefers-color-scheme: dark` fallback, toggling `.dark` (`#09090b` / `#18181b` / `#fafafa`) and `.light` (`#ffffff` / `#f4f4f5` / `#18181b`) alongside the geometric `#CC0000` `nyssa-mark.svg` emblem and favicon.
3. **Loopback CSRF & Secret Custody**: Each server launch generates a single-use `secrets.token_urlsafe(24)` session token required via `X-Nyssa-Token` on every `POST /api/*` mutation (`403 Forbidden` if missing or mismatched, with zero `Access-Control-Allow-Origin` headers). Sealed secrets (`Langfuse` `sk-lf-***`, `PostHog` `phc_***`, `OTLP` headers) use `<input type="password">`, seal via AES-256-GCM into `~/.nyssa-ai/agent-skills/otel.json`, and render only as masked `secretSealed` (`SEALED AES-256-GCM`) pills.
4. **Preview Before Mutation**: Every host merge, drift repair, hook installation, or setup action displays a syntax-highlighted unified diff modal (`diffAdded` `#4ade80` / `diffRemoved` `#f87171`) and records a restorable backup directory under `~/.nyssa-ai/agent-skills/runtime/backups/` before writing to disk.
5. **Zero Build Step or Runtime Dependencies**: The web application ships as clean, self-contained HTML5, CSS custom properties mapped to the JSON tokens above, and vanilla ES2022 JavaScript served by Python 3.12+ `http.server` with zero npm build or external CDN calls.

## 2. Global App Shell & Four-Tab Information Architecture

All four configurator views share a sticky 64px top bar (`Nyssa AI / Admin / Agent Skills Console v0.8.1`, overall health pill, `[Refresh]`, `[Stop Server]`, and `ThemeToggle` button) and a 4-tab segmented navigation bar (while `APM` package lifecycle commands stay CLI-driven via `apm.py`):

- **Tab 1 (`Skills`, default)**: Stacked two-row skill cards across installed packages (`agent-skills` + companion skills like `langfuse`) with one-click On/Off toggle switches, startup token budget and tokens-saved KPIs, companion rule badges (`+ rules/writing-voice.md`), and zero-token selective host projection backed by `~/.nyssa-ai/packages/store/`.
- **Tab 2 (`Home & Doctor`)**: Three-Scope Config card (`Global`, `Project`, `Vault`, read-only/runtime guards), Vault & Writing Voice health card, Installed Host Matrix (`Antigravity`, `Claude Code`, `Codex`, `Cursor`, `OpenClaw`, `Hermes`) with `[Diff]` and `[Sync]` buttons, and Multi-Store Telemetry summary.
- **Tab 3 (`Guided Setup`)**: Interactive form + live right-hand dry-run preview showing read-only `Global` and `Project` scopes, configurable `Vault` (`vault_root`) directory input with embedded `Browse` folder button, `Writing Voice Profile` scaffolding, target host checkboxes, optional telemetry opt-in, and one-click `[Backup & Apply Setup]`.
- **Tab 4 (`Telemetry & Stores`)**: **Capture Rules (Situation Targeting)** card (auto-discovered installed plugin checkboxes, `plugin-used` / `errors-only` / `all-turns` mode selector, excluded-directory picker), encrypted sink cards (`Langfuse` with Quick-Paste `.env` import and one-click official `langfuse/skills` installer, `PostHog` for app observability and User Paths, `Custom OTLP`), cross-host telemetry hook wiring checkboxes (`[Preview Hook Diff]` / `[Wire Selected Hosts]`), and **Historical Transcript Discovery & Watermarked Backfill** with a `Match Capture Rules only` filter.

## 3. Canonical Web Page Wireframes

### Tab 2: Unified Home & Doctor Web Page (`/#doctor`)

```text
+------------------------------------------------------------------------------------------+
|  NyssaAI Agent Skills  v0.8.0                     [Overall: HEALTHY]   [Stop Web Server] |
|  ( Skills )   ( *Home & Doctor* )   ( Guided Setup )   ( Telemetry & Stores )            |
+--------------------------------------------+---------------------------------------------+
|  Three-Scope Boundaries                    |  Installed Host Matrix          [Repair All]|
|  [OK] Global    ~/.nyssa-ai                |  Host          Ver    Hooks     Status      |
|  [OK] Project   .../NyssaAI/agent-skills   |  Antigravity   0.8.0  Session   [OK]        |
|  [OK] Vault     .../vaults/ja-vault        |  Claude Code   0.8.0  Session   [OK]        |
|  [OK] Guards    plugin ro / Global runtime |  Codex         0.7.9  Session   [DRIFT]     |
+--------------------------------------------+  Cursor        0.8.0  OnDemand  [OK]        |
|  Vault & Writing Voice Health              |  [Diff] [Repair Codex]                      |
|  PARA Vault:  ja-vault configured          +---------------------------------------------+
|  Voice Scope: [OK] Global VOICE.md         |  Multi-Store Telemetry Summary              |
|  0-inbox:     Ready for filing             |  Langfuse: [SEALED]   PostHog: [OFF]        |
|                                            |  Pending Historical Transcripts: 113        |
+--------------------------------------------+---------------------------------------------+
```

### Tab 4: Multi-Store Telemetry & Backfill Web Page (`/#telemetry`)

```text
+------------------------------------------------------------------------------------------+
|  Multi-Store Telemetry & Feature Observability     Opt-In: [ENABLED]   [Run Test Ping]   |
+--------------------------------------------+---------------------------------------------+
|  Encrypted Destination Sinks (AES-256-GCM) |  Host Lifecycle Hook Wiring                 |
|  [Langfuse: Eval & OTLP Trace Store]  [OK] |  [x] Antigravity (AGY)     Stop        [OK] |
|   Base URL:   [https://us.cloud.langfuse..] |  [ ] Claude Code           Stop/End   [OFF] |
|   Public Key: [pk-lf-....................] |  [ ] OpenAI Codex          Stop       [OFF] |
|   Secret Key: [••••••••••••••••••••••••••] |  [ ] Cursor                Stop       [OFF] |
|   Current:    SEALED pk-lf-..91            |                                             |
|   [Seal Langfuse Keys]                     |  [Preview Hook Diff]  [Wire Selected Hosts] |
|                                            +---------------------------------------------+
|  [PostHog: App & Feature User Paths] [OFF] |  Live Store Connectivity                    |
|   Host URL:   [https://us.i.posthog.com  ] |  Langfuse: HTTP 200 OK (118 ms)             |
|   API Key:    [••••••••••••••••••••••••••] |  PostHog:  Not configured                   |
|   [Seal PostHog Key]                       |                                             |
+--------------------------------------------+---------------------------------------------+
|  Historical Transcript Discovery & Watermarked Backfill         [Export 113 Pending Now] |
|  [=================>                      ]  0 / 113 exported (0 duplicates)             |
|  Source               Found     Watermarked (Skipped)     Pending     Redaction          |
|  AGY Brain Logs         111                         0         111     [STRICT]           |
|  Claude Projects          0                         0           0     [STRICT]           |
|  Codex Sessions           2                         0           2     [STRICT]           |
|  Runtime Usage Log        0                         0           0     [STRICT]           |
+------------------------------------------------------------------------------------------+
```

## 4. Required Web UI Interaction States

Every tab and API action implements six deterministic states:

1. **Loading / Async Action (`loading`)**: Button spinner/disabled state during live HTTP store pings, package installs, or transcript backfills (`prefers-reduced-motion` falls back to static `Working...` label).
2. **Empty / Unconfigured (`empty`)**: Clear call-to-action card with pre-filled defaults (such as `https://us.cloud.langfuse.com` and `https://us.i.posthog.com`).
3. **Healthy / Verified (`healthy`)**: Green `statusHealthy` (`#22c55e`) pills with verified SHA-256 lockfile and watermark badges.
4. **Drift & Diff Modal (`warning` + `diff-preview`)**: Amber `statusWarning` (`#f59e0b`) badge paired with an accessible `<dialog>` modal rendering color-coded `+` / `-` diff lines and the exact backup path before confirmation.
5. **Error / Auth Failure (`error`)**: Red `statusError` (`#ef4444`) toast/alert showing exact HTTP status or boundary error (`Langfuse HTTP 401: check Public/Secret key pair`) with zero secret exposure.
6. **Keyboard & Screen-Reader Accessibility (`focus`)**: Semantic HTML landmarks (`<header>`, `<nav role="tablist">`, `<main>`, `<dialog>`), visible `:focus-visible` `#38bdf8` outlines, `<label for="...">` bindings on every input, and responsive 2-column desktop to 1-column mobile/narrow-window CSS grid (`@media (max-width: 900px)`).
