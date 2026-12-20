"""Responsibility: Vanilla ES2022 client controller script driving the 4-tab Local Web Console over CSRF-protected loopback fetch calls.
Public interface:
`-- WEB_CLIENT_JS
"""

from __future__ import annotations

WEB_CLIENT_JS = r"""
let STATE = null;
let DIR_TARGET_INPUT = null;
let DIR_CURRENT_PATH = '';

function esc(v) {
  return String(v ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function pill(status, label) {
  const s = String(status || '').toUpperCase();
  const txt = esc(label || status);
  if (s === 'OK' || s === 'PINNED' || s === 'LOCKED' || s === 'HEALTHY') return `<span class="pill pill-ok">${txt}</span>`;
  if (s === 'SEALED') return `<span class="pill pill-sealed">${txt}</span>`;
  if (s === 'WARN' || s === 'DRIFT' || s === 'UPDATE') return `<span class="pill pill-warn">${txt}</span>`;
  if (s === 'ERR' || s === 'ERROR') return `<span class="pill pill-err">${txt}</span>`;
  return `<span class="pill pill-muted">${txt}</span>`;
}

function notify(msg, isError = false) {
  const el = document.getElementById('toast');
  el.style.borderColor = isError ? 'var(--error)' : 'var(--accent)';
  el.textContent = msg;
  el.classList.add('visible');
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.remove('visible'), 5000);
}

async function apiPost(path, body = {}, btn = null) {
  const prev = btn ? btn.textContent : '';
  if (btn) { btn.disabled = true; btn.textContent = 'Working...'; }
  try {
    const res = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Nyssa-Token': window.NYSSA_CSRF },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok || data.passed === false) {
      notify(data.error || data.message || `Request failed (${res.status})`, true);
    }
    await loadState();
    return data;
  } catch (err) {
    notify(String(err), true);
    return { passed: false };
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = prev; }
  }
}

function showDiffModal(title, lines) {
  document.getElementById('modal-title').textContent = title;
  const html = (lines || ['No pending changes.']).map(ln => {
    const s = String(ln);
    if (s.startsWith('+')) return `<div class="diff-add">${esc(s)}</div>`;
    if (s.startsWith('-')) return `<div class="diff-del">${esc(s)}</div>`;
    return `<div>${esc(s)}</div>`;
  }).join('');
  document.getElementById('modal-diff').innerHTML = html;
  document.getElementById('diff-modal').showModal();
}

function switchTab(tabId) {
  document.querySelectorAll('.tab-btn').forEach(b => {
    b.setAttribute('aria-selected', b.dataset.tab === tabId ? 'true' : 'false');
  });
  document.querySelectorAll('.tab-panel').forEach(p => {
    p.classList.toggle('active', p.id === `panel-${tabId}`);
  });
  history.replaceState(null, '', `#${tabId}`);
}

function renderSkills(sk) {
  const tot = sk?.total_count ?? 0;
  const en = sk?.enabled_count ?? 0;
  document.getElementById('sk-kpi-enabled').textContent = `${en} / ${tot} enabled`;
  document.getElementById('sk-kpi-active-tok').textContent = `~${sk?.active_tokens ?? 0} tok`;
  document.getElementById('sk-kpi-saved-tok').textContent = `~${sk?.saved_tokens ?? 0} tok saved`;
  document.getElementById('skills-list').innerHTML = (sk?.skills || []).map(s => {
    const rules = (s.companion_rules || []).map(r => `<span class="pill pill-sealed">+ ${esc(r)}</span>`).join('');
    const tokPill = s.enabled ? pill('OK', `~${s.estimated_tokens} tok`) : pill('OFF', `0 tok (saved ~${s.estimated_tokens})`);
    return `<div class="skill-item ${s.enabled ? '' : 'off'}">
      <div class="skill-head">
        <div class="skill-meta">
          <label class="switch" title="Toggle ${esc(s.name)}"><input type="checkbox" ${s.enabled ? 'checked' : ''} onchange='toggleSkill(${JSON.stringify(s.name)}, this.checked, this)'><span class="slider"></span></label>
          <span class="skill-name">${esc(s.name)}</span>
          <span class="pill pill-muted">${esc(s.package)} v${esc(s.version)}</span>
          ${rules}
          <span class="mono muted" style="font-size:11.5px">${esc((s.hosts || []).join(', '))}</span>
        </div>
        <div>${tokPill}</div>
      </div>
      <div class="skill-desc">${esc(s.summary)}</div>
    </div>`;
  }).join('');
}
async function toggleSkill(skill, enabled, cb) {
  if (cb) cb.disabled = true;
  const r = await apiPost('/api/skills/toggle', { skill, enabled });
  if (cb) cb.disabled = false;
  if (r.passed) notify(`${skill} ${enabled ? 'enabled and restored to hosts' : 'disabled (0 startup tokens)'}.`);
}
async function setAllSkills(enabled, btn) {
  const r = await apiPost('/api/skills/toggle', { all: true, enabled }, btn);
  if (r.passed) notify('Enabled and projected all skills across hosts.');
}
function renderDoctor(doc, tel) {
  const sc = doc.scopes || {};
  document.getElementById('brand-ver').textContent = `v${doc.version || '0.8.0'}`;
  const ov = doc.overall_status || 'OK';
  document.getElementById('overall-pill').innerHTML = pill(ov, ov === 'OK' ? 'Overall: HEALTHY' : `Overall: ${ov}`);

  const scopeRows = [
    ['Global (~/.nyssa-ai)', sc.global?.path, sc.global?.status],
    ['Project (repo_root)', sc.project?.path, sc.project?.status],
    ['Vault (vault_root)', sc.vault?.path, sc.vault?.status],
    ['Guardrails', 'plugin_root read-only / Global runtime', sc.guardrails?.status],
  ].map(([k, p, st]) => `<div class="kv-row"><div><strong>${esc(k)}</strong><div class="mono muted">${esc(p)}</div></div>${pill(st, st)}</div>`).join('');
  document.getElementById('doctor-scopes').innerHTML = scopeRows;

  const v = doc.vault || {};
  const vc = doc.voice || {};
  document.getElementById('doctor-vault-voice').innerHTML = `
    <div class="kv-row"><span>PARA Vault</span><span>${pill(v.passed ? 'OK' : 'ERR', v.configured ? `${v.moc_count} MOCs, ${v.error_count} findings` : 'Unset')}</span></div>
    <div class="kv-row"><span>0-inbox Pending</span><span class="mono">${esc(v.inbox_count ?? 0)} item(s)</span></div>
    <div class="kv-row"><span>Writing Voice Profile</span><span>${vc.is_default_fallback ? pill('WARN', 'Shipped Baseline') : pill('OK', `Active: ${vc.scope}`)}</span></div>
  `;

  const diffs = doc.repair_diffs || {};
  const hostRows = (doc.hosts || []).map(h => {
    const st = !h.installed ? pill('OFF', 'ABSENT') : (h.healthy ? pill('OK', 'OK') : pill('WARN', 'DRIFT'));
    const hDiff = JSON.stringify(diffs[h.host] || [`Sync staged bundle to ${h.host} (${doc.version})`]).replace(/'/g, '&#39;');
    return `<tr>
      <td><strong>${esc(h.host)}</strong></td>
      <td class="mono">${esc(h.installed_version || '--')}</td>
      <td class="mono">${esc(h.hook_delivery)}</td>
      <td>${st}</td>
      <td>
        <button class="btn" onclick='showDiffModal("Preview: ${esc(h.host)}", ${hDiff})'>Diff</button>
        <button class="btn btn-primary" onclick='repairHost("${esc(h.host)}", this)'>${h.installed ? 'Sync' : 'Install'}</button>
      </td>
    </tr>`;
  }).join('');
  document.getElementById('doctor-hosts-body').innerHTML = hostRows;

  const sinks = (tel.sinks || []).map(s => `<div class="kv-row"><span>${esc(s.name)}</span>${s.configured ? pill('SEALED', s.masked_auth) : pill('OFF', 'OFF')}</div>`).join('');
  const pendingCnt = tel.backfill?.total_pending ?? 0;
  document.getElementById('doctor-telemetry').innerHTML = sinks + `<div class="kv-row"><span>Pending Historical Transcripts</span><span class="mono">${esc(pendingCnt)}</span></div>`;
}

function renderSetup(setup, doc) {
  const gEl = document.getElementById('setup-global-path');
  if (gEl && doc.scopes?.global?.path) gEl.textContent = doc.scopes.global.path;
  const pEl = document.getElementById('setup-project-path');
  const hasProj = Boolean(doc.scopes?.project?.detected);
  if (pEl && doc.scopes?.project?.path) pEl.textContent = doc.scopes.project.path;
  const projOpt = document.getElementById('opt-project-scope');
  if (projOpt) projOpt.disabled = !hasProj;
  const vInput = document.getElementById('setup-vault');
  if (!vInput.dataset.touched && doc.vault?.configured) vInput.value = doc.vault.path;
  const actions = (setup.planned_actions || []).map(a =>
    `<div class="kv-row"><div><span class="pill pill-muted">${esc(a.kind)}</span> <span class="mono">${esc(a.target)}</span></div><span class="muted">${esc(a.detail)}</span></div>`
  ).join('');
  document.getElementById('setup-preview').innerHTML = actions || '<div class="muted">Configure options on the left and click Apply Setup.</div>';
}

function renderTelemetry(tel) {
  document.getElementById('tel-opt-pill').innerHTML = pill(tel.opt_in_enabled ? 'OK' : 'OFF', tel.opt_in_enabled ? 'Opt-In: ENABLED' : 'Opt-In: DISABLED');
  const byId = Object.fromEntries((tel.sinks || []).map(s => [s.id, s]));
  ['langfuse', 'posthog', 'otlp'].forEach(id => {
    const s = byId[id] || {};
    const badgeEl = document.getElementById(`badge-${id}`);
    if (badgeEl) badgeEl.innerHTML = s.configured ? pill('SEALED', s.masked_auth) : pill('OFF', 'Not Configured');
    const urlEl = document.getElementById(`url-${id}`);
    if (urlEl && !urlEl.dataset.touched && s.url && !s.url.startsWith('(')) urlEl.value = s.url;
  });
  const lfSkill = tel.companion_skills?.langfuse;
  const lfBadge = document.getElementById('badge-lf-skill');
  if (lfBadge) lfBadge.innerHTML = lfSkill?.installed ? pill('OK', 'INSTALLED') : pill('OFF', 'OPTIONAL');

  document.getElementById('tel-hooks-list').innerHTML = (tel.host_hooks || []).map(h => `
    <label class="check-row">
      <input type="checkbox" class="tel-host-cb" value="${esc(h.host)}" ${h.wired ? 'checked' : ''}>
      <span style="min-width:110px"><strong>${esc(h.host)}</strong></span>
      <span class="mono muted" style="flex:1">${esc(h.events)}</span>
      ${pill(h.wired ? 'OK' : 'OFF', h.wired ? 'WIRED' : 'OFF')}
    </label>`).join('');

  const bf = tel.backfill || {};
  const tot = bf.total_found || 0;
  const done = bf.total_watermarked || 0;
  const pend = bf.total_pending || 0;
  const pct = tot > 0 ? Math.round((done / tot) * 100) : 0;
  document.getElementById('bf-bar').style.width = `${pct}%`;
  document.getElementById('bf-caption').textContent = `${done} / ${tot} exported (${pend} pending, 0 duplicates)`;
  document.getElementById('btn-export').textContent = pend > 0 ? `Export ${pend} Pending Transcript(s)` : 'All Transcripts Exported';
  document.getElementById('bf-tbody').innerHTML = Object.entries(bf.sources || {}).map(([name, c]) =>
    `<tr><td><strong>${esc(name)}</strong></td><td class="mono">${c.found}</td><td class="mono">${c.watermarked}</td><td class="mono">${c.pending}</td><td>${pill('SEALED', 'STRICT')}</td></tr>`
  ).join('');
}

async function loadState() {
  const res = await fetch('/api/state');
  STATE = await res.json();
  renderSkills(STATE.skills);
  renderDoctor(STATE.doctor, STATE.telemetry);
  renderSetup(STATE.setup, STATE.doctor);
  renderTelemetry(STATE.telemetry);
}
async function repairHost(host, btn) { const r = await apiPost('/api/doctor/repair', { host }, btn); if (r.passed) notify(`Synced ${host} (backup saved).`); }
async function applySetupWizard(btn) {
  const hosts = [...document.querySelectorAll('.wiz-host-cb:checked')].map(el => el.value);
  const r = await apiPost('/api/setup/apply', {
    install_scope: document.getElementById('setup-scope').value, voice_scope: document.getElementById('setup-voice').value,
    vault_root: document.getElementById('setup-vault').value.trim() || null, selected_hosts: hosts, telemetry_enabled: document.getElementById('setup-tel').checked,
  }, btn);
  if (r.passed) notify(`Setup applied -> ${r.config_path}`);
}
async function openFallbackDirBrowser(inputId, startDir) { DIR_TARGET_INPUT = inputId; await loadFallbackDir(startDir || ''); document.getElementById('dir-modal').showModal(); }
async function loadFallbackDir(targetPath) {
  const res = await fetch('/api/list-directories', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Nyssa-Token': window.NYSSA_CSRF }, body: JSON.stringify({ path: targetPath }) });
  const data = await res.json();
  DIR_CURRENT_PATH = data.current || ''; document.getElementById('dir-current-path').value = DIR_CURRENT_PATH;
  let rows = data.parent ? `<div class="dir-item" onclick='loadFallbackDir(${JSON.stringify(data.parent)})'><span>.. (Parent Directory)</span><span class="muted">Up</span></div>` : '';
  rows += (data.directories || []).map(d => `<div class="dir-item" onclick='loadFallbackDir(${JSON.stringify(d.path)})'><span>${esc(d.name)}</span><span class="muted">Open</span></div>`).join('');
  document.getElementById('dir-list-box').innerHTML = rows || '<div class="dir-item muted">No subdirectories</div>';
}

function confirmFallbackDir() {
  const chosen = document.getElementById('dir-current-path').value.trim();
  if (DIR_TARGET_INPUT && chosen) { const inp = document.getElementById(DIR_TARGET_INPUT); inp.value = chosen; inp.dataset.touched = '1'; }
  document.getElementById('dir-modal').close();
}
async function pickDirectory(inputId, btn) {
  const inp = document.getElementById(inputId);
  const currentVal = inp ? inp.value.trim() : '';
  const initialDir = currentVal && !currentVal.startsWith('github:') ? currentVal : '';
  const prevHtml = btn.innerHTML;
  btn.disabled = true; btn.textContent = 'Choosing...';
  try {
    const res = await fetch('/api/pick-directory', {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Nyssa-Token': window.NYSSA_CSRF },
      body: JSON.stringify({ initial_dir: initialDir }),
    });
    const data = await res.json();
    if (data.fallback_modal) await openFallbackDirBrowser(inputId, initialDir);
    else if (data.passed && data.path && inp) { inp.value = data.path; inp.dataset.touched = '1'; inp.focus(); }
  } catch (err) { notify(String(err), true); }
  finally { btn.disabled = false; btn.innerHTML = prevHtml; }
}
function parseLangfusePaste(el) {
  const raw = el.value || '';
  if (!raw.includes('LANGFUSE_') && !/sk-lf-[A-Za-z0-9-]{16,}/.test(raw)) return;
  const isMasked = v => /[\u2022\u2026]|\*\*\*|\.\.\./.test(v);
  const kv = {};
  raw.split(/\r?\n/).forEach(ln => {
    const m = ln.match(/^\s*(?:export\s+|\$env:)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+?)\s*$/);
    if (!m) return;
    const val = m[2].trim().replace(/^(['"])(.*)\1$/, '$2').trim();
    if (val && !isMasked(val)) kv[m[1].toUpperCase()] = val;
  });
  const url = kv.LANGFUSE_BASE_URL || kv.LANGFUSE_HOST || '';
  const pk = kv.LANGFUSE_PUBLIC_KEY || '';
  let sk = kv.LANGFUSE_SECRET_KEY || '';
  if (!sk) { const mSk = raw.match(/\b(sk-lf-[A-Za-z0-9-]{16,})\b/); if (mSk && !isMasked(mSk[1])) sk = mSk[1]; }
  if (url) { const u = document.getElementById('url-langfuse'); u.value = url; u.dataset.touched = '1'; }
  if (pk) document.getElementById('pk-langfuse').value = pk;
  if (sk) document.getElementById('sk-langfuse').value = sk;
  if (pk || sk) { el.value = ''; notify('Parsed Langfuse block; click Seal & Save Langfuse to encrypt.'); }
}
async function installLangfuseSkill(btn) {
  const hosts = [...document.querySelectorAll('.tel-host-cb:checked')].map(el => el.value);
  const targetHosts = hosts.length ? hosts : ['antigravity', 'claude-code', 'codex', 'cursor'];
  const r = await apiPost('/api/telemetry/install-langfuse-skill', { hosts: targetHosts }, btn);
  if (r.passed) notify(`Installed official Langfuse skill v${r.version} across ${(r.hosts || []).join(', ')}.`);
}
async function saveSink(sink, btn) {
  const body = { sink, url: document.getElementById(`url-${sink}`).value.trim() };
  if (sink === 'langfuse') {
    body.public_key = document.getElementById('pk-langfuse').value.trim();
    body.secret_key = document.getElementById('sk-langfuse').value.trim();
    body.env_block = document.getElementById('env-langfuse').value.trim();
  } else {
    body.api_key = document.getElementById(`ak-${sink}`).value.trim();
  }
  const r = await apiPost('/api/telemetry/configure-sink', body, btn);
  if (r.passed) {
    ['env-langfuse', 'sk-langfuse', 'ak-posthog', 'ak-otlp'].forEach(id => { const el = document.getElementById(id); if (el) el.value = ''; });
    notify(`Sealed ${sink} credentials with AES-256-GCM.`);
  }
}
async function runPing(btn) {
  const r = await apiPost('/api/telemetry/validate', {}, btn);
  const box = document.getElementById('ping-results');
  if (!r.stores || !r.stores.length) {
    box.innerHTML = `<div class="muted">${esc(r.message || 'No stores configured.')}</div>`;
    return;
  }
  box.innerHTML = r.stores.map(s =>
    `<div class="kv-row"><div><strong>${esc(s.sink)}</strong><div class="mono muted">${esc(s.guidance || s.endpoint)}</div></div>${pill(s.delivered ? 'OK' : 'ERR', `HTTP ${s.status_code} (${s.latency_ms} ms)`)}</div>`
  ).join('');
  if (r.passed) notify('All configured telemetry stores responded HTTP 2xx.');
}
async function wireHooks(previewOnly, btn) {
  const hosts = [...document.querySelectorAll('.tel-host-cb:checked')].map(el => el.value);
  const r = await apiPost('/api/telemetry/hooks', { action: previewOnly ? 'diff' : 'apply', hosts }, btn);
  if (previewOnly) {
    const lines = Object.entries(r.diffs || {}).flatMap(([h, d]) => [`=== ${h} ===`, ...String(d).split('\n')]);
    showDiffModal('Dry-Run Telemetry Hook Merge Preview', lines);
  } else if (r.passed) {
    notify(`Wired hooks for ${(r.wired_hosts || []).join(', ')} (op_id: ${r.op_id}).`);
  }
}
async function runBackfill(btn) {
  const r = await apiPost('/api/telemetry/export', {}, btn);
  if (r.passed) notify(`Exported ${r.exported_files} transcript(s); skipped ${r.skipped_watermarked} watermarked.`);
}
async function stopServer(btn) {
  await apiPost('/api/shutdown', {}, btn);
  document.body.innerHTML = '<div style="padding:48px;text-align:center"><h2>Local Web Console Stopped</h2><p class="muted">You may close this browser tab.</p></div>';
}

window.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.tab-btn').forEach(b => b.addEventListener('click', () => switchTab(b.dataset.tab)));
  const hash = location.hash.replace('#', '') || window.NYSSA_INITIAL_TAB || 'skills';
  switchTab(['skills','doctor','setup','telemetry'].includes(hash) ? hash : 'skills');
  loadState();
});
"""
