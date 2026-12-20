"""Responsibility: Vanilla ES2022 client controller script driving the 4-tab Local Web Console over CSRF-protected loopback fetch calls.
Public interface:
`-- WEB_CLIENT_JS
"""

from __future__ import annotations

from setup_doctor.web_hooks_js import WEB_HOOKS_JS
from setup_doctor.web_telemetry_js import WEB_TELEMETRY_JS

_CORE_CLIENT_JS = r"""
let STATE = null, DIR_TARGET_INPUT = null, DIR_CURRENT_PATH = '';
const SUN_SVG = '<svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z"/></svg>';
const MOON_SVG = '<svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z"/></svg>';
function syncThemeIcon() {
  const btn = document.getElementById('theme-toggle'); if (!btn) return;
  const isDark = document.documentElement.classList.contains('dark');
  btn.innerHTML = isDark ? SUN_SVG : MOON_SVG;
  const lbl = isDark ? 'Switch to light mode' : 'Switch to dark mode';
  btn.setAttribute('aria-label', lbl); btn.setAttribute('title', lbl);
}
function toggleTheme() {
  const nextDark = !document.documentElement.classList.contains('dark');
  document.documentElement.classList.toggle('dark', nextDark); document.documentElement.classList.toggle('light', !nextDark);
  try { localStorage.setItem('theme', nextDark ? 'dark' : 'light'); } catch (e) {}
  syncThemeIcon();
}
function esc(v) { return String(v ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }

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
  el.style.borderColor = isError ? 'var(--danger-emphasis)' : 'var(--accent-emphasis)';
  el.textContent = msg; el.classList.add('visible');
  clearTimeout(window.__toastTimer); window.__toastTimer = setTimeout(() => el.classList.remove('visible'), 5000);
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
  document.querySelectorAll('.tab-btn').forEach(b => b.setAttribute('aria-selected', b.dataset.tab === tabId ? 'true' : 'false'));
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.toggle('active', p.id === `panel-${tabId}`));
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
  if (doc.version) document.getElementById('brand-ver').textContent = `v${doc.version}`;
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

async function loadState() {
  const res = await fetch('/api/state');
  STATE = await res.json();
  renderSkills(STATE.skills);
  renderHooks(STATE.hooks);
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
async function stopServer(btn) {
  await apiPost('/api/shutdown', {}, btn);
  document.body.innerHTML = '<div style="padding:48px;text-align:center"><h2>Local Web Console Stopped</h2><p class="muted">You may close this browser tab.</p></div>';
}

window.addEventListener('DOMContentLoaded', () => {
  syncThemeIcon();
  document.querySelectorAll('.tab-btn').forEach(b => b.addEventListener('click', () => switchTab(b.dataset.tab)));
  const hash = location.hash.replace('#', '') || window.NYSSA_INITIAL_TAB || 'skills';
  switchTab(['skills','hooks','doctor','setup','telemetry'].includes(hash) ? hash : 'skills');
  loadState();
});
"""

WEB_CLIENT_JS = _CORE_CLIENT_JS + WEB_HOOKS_JS + WEB_TELEMETRY_JS
