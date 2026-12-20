"""Responsibility: Render the self-contained 4-tab Local Web Console HTML5 document combining token CSS and client JS.
Public interface:
`-- build_web_console_html()
"""

from __future__ import annotations

import json

from setup_doctor.web_client_js import WEB_CLIENT_JS
from setup_doctor.web_styles import WEB_CONSOLE_CSS


_FOLDER_BTN_ICON = (
    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>'
)


def build_web_console_html(*, csrf_token: str, initial_tab: str = "skills") -> str:
    """Return the complete self-contained HTML5 page for the 4-tab Local Web Console."""
    safe_token = json.dumps(csrf_token)
    safe_tab = json.dumps(initial_tab)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>NyssaAI Agent Skills Console</title>
  <style>{WEB_CONSOLE_CSS}</style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <span>NyssaAI Agent Skills</span>
      <span class="brand-ver" id="brand-ver">v0.8.0</span>
      <span id="overall-pill"></span>
    </div>
    <div class="top-actions">
      <button class="btn" onclick="loadState()">Refresh</button>
      <button class="btn btn-danger" onclick="stopServer(this)">Stop Web Server</button>
    </div>
  </header>

  <main class="shell">
    <nav class="tablist" role="tablist" aria-label="Agent Skills Console">
      <button class="tab-btn" role="tab" data-tab="skills" aria-selected="true">Skills</button>
      <button class="tab-btn" role="tab" data-tab="doctor" aria-selected="false">Home & Doctor</button>
      <button class="tab-btn" role="tab" data-tab="setup" aria-selected="false">Guided Setup</button>
      <button class="tab-btn" role="tab" data-tab="telemetry" aria-selected="false">Telemetry & Stores</button>
    </nav>

    <section class="tab-panel active" id="panel-skills" role="tabpanel">
      <div class="kpi-strip">
        <div class="kpi-box"><div class="kpi-val" id="sk-kpi-enabled">--</div><div class="kpi-lbl">Active Skills Projected to Hosts</div></div>
        <div class="kpi-box"><div class="kpi-val" id="sk-kpi-active-tok">--</div><div class="kpi-lbl">Active Startup Context Budget</div></div>
        <div class="kpi-box"><div class="kpi-val" id="sk-kpi-saved-tok" style="color:var(--healthy)">0 tok</div><div class="kpi-lbl">Startup Context Saved (0 tok per disabled skill)</div></div>
      </div>
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Installed Skills &amp; Zero-Token Selective Host Projection</h2>
            <div class="muted" style="font-size:12.5px;margin-top:3px">Turning a skill off prunes its <code>SKILL.md</code> (and companion rules) from coding hosts while keeping a clean copy in <code>~/.nyssa-ai/packages/store/</code>.</div>
          </div>
          <div class="btn-row" style="margin-top:0">
            <button class="btn" onclick="setAllSkills(true, this)">Enable All</button>
          </div>
        </div>
        <div class="skill-list" id="skills-list"></div>
      </div>
    </section>

    <section class="tab-panel" id="panel-doctor" role="tabpanel">
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h2 class="card-title">Three-Scope Boundaries</h2></div>
          <div id="doctor-scopes"></div>
        </div>
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Installed Host Matrix</h2>
            <button class="btn btn-primary" onclick="repairHost('all', this)">Sync All Drifted</button>
          </div>
          <table>
            <thead><tr><th>Host</th><th>Ver</th><th>Hooks</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody id="doctor-hosts-body"></tbody>
          </table>
        </div>
      </div>
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h2 class="card-title">Vault &amp; Writing Voice Health</h2></div>
          <div id="doctor-vault-voice"></div>
        </div>
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Multi-Store Telemetry Summary</h2>
            <button class="btn" onclick="switchTab('telemetry')">Configure Stores</button>
          </div>
          <div id="doctor-telemetry"></div>
        </div>
      </div>
    </section>

    <section class="tab-panel" id="panel-setup" role="tabpanel">
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h2 class="card-title">Three-Scope Directories &amp; Preferences</h2></div>
          <div class="kv-row">
            <div><strong>1. Global Scope</strong><div class="mono muted" id="setup-global-path">~/.nyssa-ai</div></div>
            <span class="pill pill-muted">Auto (User Home)</span>
          </div>
          <div class="kv-row" style="margin-bottom:14px">
            <div><strong>2. Project Scope</strong><div class="mono muted" id="setup-project-path">(auto-detected from cwd)</div></div>
            <span class="pill pill-muted">Auto (Current Repo)</span>
          </div>
          <div class="field">
            <label for="setup-vault">3. Vault Scope: Default PARA Vault Root (0 .nyssa-ai files placed inside vault)</label>
            <div class="path-input-wrap">
              <input type="text" id="setup-vault" placeholder="C:\\Users\\you\\workspace\\vaults\\my-vault" oninput="this.dataset.touched='1'">
              <button type="button" class="path-browse-btn" onclick="pickDirectory('setup-vault', this)" title="Select vault directory">{_FOLDER_BTN_ICON}<span>Browse</span></button>
            </div>
          </div>
          <div class="field">
            <label for="setup-scope">Where to Save Configuration</label>
            <select id="setup-scope"><option value="global">Global (~/.nyssa-ai/agent-skills/config.json)</option><option value="project" id="opt-project-scope">Current Project (.nyssa-ai/agent-skills/config.json)</option></select>
          </div>
          <div class="field">
            <label for="setup-voice">Writing Voice Profile</label>
            <select id="setup-voice"><option value="global">Scaffold Personal Global VOICE.md</option><option value="baseline">Keep Shipped Read-Only Baseline</option></select>
          </div>
          <div class="field">
            <label>Target AI Coding Hosts</label>
            <label class="check-row"><input type="checkbox" class="wiz-host-cb" value="antigravity" checked> Google Antigravity (AGY)</label>
            <label class="check-row"><input type="checkbox" class="wiz-host-cb" value="claude-code" checked> Claude Code</label>
            <label class="check-row"><input type="checkbox" class="wiz-host-cb" value="codex" checked> OpenAI Codex</label>
            <label class="check-row"><input type="checkbox" class="wiz-host-cb" value="cursor" checked> Cursor / Grok Bot</label>
            <label class="check-row"><input type="checkbox" class="wiz-host-cb" value="hermes"> Hermes Agent</label>
          </div>
          <label class="check-row"><input type="checkbox" id="setup-tel" checked> Enable Multi-Store Telemetry Opt-In</label>
          <div class="btn-row"><button class="btn btn-primary" onclick="applySetupWizard(this)">Backup &amp; Apply Setup</button></div>
        </div>
        <div class="card">
          <div class="card-header"><h2 class="card-title">Atomic Planned Changes &amp; Rollback Guard</h2></div>
          <div id="setup-preview"></div>
        </div>
      </div>
    </section>

    <section class="tab-panel" id="panel-telemetry" role="tabpanel">
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h2 class="card-title">Langfuse (Eval &amp; OTLP Trace Store)</h2><span id="badge-langfuse"></span></div>
          <div class="field">
            <label for="env-langfuse">Quick Paste from Langfuse (.env block or full key modal)</label>
            <textarea id="env-langfuse" rows="2" class="mono" style="width:100%;background:#090e1a;color:var(--text);border:1px solid var(--border);border-radius:6px;padding:7px 10px;font-size:12px;resize:vertical" placeholder="Paste LANGFUSE_SECRET_KEY / LANGFUSE_PUBLIC_KEY / LANGFUSE_BASE_URL block here" oninput="parseLangfusePaste(this)"></textarea>
          </div>
          <div class="field"><label for="url-langfuse">Base URL</label><input type="url" id="url-langfuse" value="https://us.cloud.langfuse.com" oninput="this.dataset.touched='1'"></div>
          <div class="field"><label for="pk-langfuse">Public Key (pk-lf-... or cmx...)</label><input type="text" id="pk-langfuse" placeholder="pk-lf-... or cmx..."></div>
          <div class="field"><label for="sk-langfuse">Secret Key (sealed AES-256-GCM in ~/.nyssa-ai)</label><input type="password" id="sk-langfuse" placeholder="sk-lf-..."></div>
          <div class="kv-row" style="margin-top:6px">
            <div><strong>Official Langfuse Skill</strong><div class="mono muted">langfuse/skills --skill "langfuse"</div></div>
            <span id="badge-lf-skill"></span>
          </div>
          <div class="btn-row">
            <button class="btn btn-primary" onclick="saveSink('langfuse', this)">Seal &amp; Save Langfuse</button>
            <button class="btn" onclick="installLangfuseSkill(this)">Install Official Langfuse Skill</button>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h2 class="card-title">PostHog (App Observability &amp; User Paths)</h2><span id="badge-posthog"></span></div>
          <div class="field"><label for="url-posthog">PostHog Host</label><input type="url" id="url-posthog" value="https://us.i.posthog.com" oninput="this.dataset.touched='1'"></div>
          <div class="field"><label for="ak-posthog">Project API Key (phc_..., sealed AES-256-GCM)</label><input type="password" id="ak-posthog" placeholder="phc_..."></div>
          <p class="muted" style="font-size:12.5px;margin:6px 0">Streams feature User Paths (<code>nyssa://&lt;host&gt;/&lt;skill&gt;/&lt;workflow&gt;</code>) and <code>$ai_span</code> turn summaries.</p>
          <div class="btn-row"><button class="btn btn-primary" onclick="saveSink('posthog', this)">Seal &amp; Save PostHog</button></div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h2 class="card-title">Custom OTLP/HTTP &amp; Live Connectivity Ping</h2><span id="tel-opt-pill"></span></div>
          <div class="field"><label for="url-otlp">Custom OTLP Traces Endpoint (optional)</label><input type="url" id="url-otlp" placeholder="https://collector.example/v1/traces" oninput="this.dataset.touched='1'"></div>
          <div class="field"><label for="ak-otlp">Authorization Header (optional, sealed)</label><input type="password" id="ak-otlp" placeholder="Bearer ..."></div>
          <div class="btn-row">
            <button class="btn" onclick="saveSink('otlp', this)">Save Custom OTLP</button>
            <button class="btn btn-primary" onclick="runPing(this)">Run Live Test Ping</button>
          </div>
          <div id="ping-results" style="margin-top:12px"></div>
        </div>

        <div class="card">
          <div class="card-header"><h2 class="card-title">Cross-Host Telemetry Hook Wiring</h2><span id="badge-otlp" style="display:none"></span></div>
          <div id="tel-hooks-list"></div>
          <div class="btn-row">
            <button class="btn" onclick="wireHooks(true, this)">Preview Hook Diff</button>
            <button class="btn btn-primary" onclick="wireHooks(false, this)">Wire Selected Hosts</button>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Historical Transcript Discovery &amp; Watermarked Backfill</h2>
          <button class="btn btn-primary" id="btn-export" onclick="runBackfill(this)">Export Pending Transcripts</button>
        </div>
        <div class="muted" id="bf-caption">Scanning local transcripts...</div>
        <div class="progress-track"><div class="progress-bar" id="bf-bar" style="width:0%"></div></div>
        <table>
          <thead><tr><th>Source</th><th>Found</th><th>Watermarked (Skipped)</th><th>Pending</th><th>Redaction</th></tr></thead>
          <tbody id="bf-tbody"></tbody>
        </table>
      </div>
    </section>
  </main>

  <dialog id="diff-modal">
    <div class="card-header">
      <h3 class="card-title" id="modal-title">Dry-Run Diff Preview</h3>
      <button class="btn" onclick="document.getElementById('diff-modal').close()">Close</button>
    </div>
    <div class="diff-box" id="modal-diff"></div>
  </dialog>

  <dialog id="dir-modal">
    <div class="card-header">
      <h3 class="card-title">Select Directory</h3>
      <button class="btn" onclick="document.getElementById('dir-modal').close()">Cancel</button>
    </div>
    <div class="field">
      <label for="dir-current-path">Directory Path</label>
      <input type="text" id="dir-current-path" onkeydown="if(event.key==='Enter')loadFallbackDir(this.value)">
    </div>
    <div class="dir-list" id="dir-list-box"></div>
    <div class="btn-row" style="justify-content:flex-end">
      <button class="btn" onclick="loadFallbackDir(document.getElementById('dir-current-path').value)">Go</button>
      <button class="btn btn-primary" onclick="confirmFallbackDir()">Select This Folder</button>
    </div>
  </dialog>

  <div class="toast" id="toast" role="status" aria-live="polite"></div>
  <script>window.NYSSA_CSRF = {safe_token}; window.NYSSA_INITIAL_TAB = {safe_tab}; {WEB_CLIENT_JS}</script>
</body>
</html>
"""
