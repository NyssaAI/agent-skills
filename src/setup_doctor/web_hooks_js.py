"""Responsibility: HTML tab panel and ES2022 client controller for the top-level per-plugin Hooks configurator tab.
Public interface:
+-- HOOKS_TAB_PANEL_HTML
`-- WEB_HOOKS_JS
"""

from __future__ import annotations

HOOKS_TAB_PANEL_HTML = """    <section class="tab-panel" id="panel-hooks" role="tabpanel">
      <div class="kpi-strip">
        <div class="kpi-box"><div class="kpi-val" id="hk-kpi-active">--</div><div class="kpi-lbl">Active Lifecycle Hooks Projected</div></div>
        <div class="kpi-box"><div class="kpi-val" id="hk-kpi-plugins">--</div><div class="kpi-lbl">Plugins with Configurable Hooks</div></div>
        <div class="kpi-box"><div class="kpi-val" id="hk-kpi-conflicts">0</div><div class="kpi-lbl">Official Host Telemetry Guards</div></div>
      </div>
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Per-Plugin Lifecycle Hooks &amp; Multi-Host Projection</h2>
            <div class="muted" style="font-size:12.5px;margin-top:3px">Toggle all hooks for a plugin or configure individual hooks (<code>PreToolUse</code>, <code>SessionStart</code>, <code>Stop</code>, <code>SessionEnd</code>) per host while preserving user-authored settings and <code>lock.json</code> SHA-256 digests.</div>
          </div>
          <div class="btn-row" style="margin-top:0">
            <button class="btn" onclick="previewHooksDiff(null, this)">Preview All Diffs</button>
            <button class="btn btn-primary" onclick="applyAllHooks(this)">Sync All Hosts</button>
          </div>
        </div>
        <div id="hooks-conflict-banner" style="margin-bottom:10px"></div>
        <div class="skill-list" id="hooks-plugin-list"></div>
      </div>
    </section>"""

WEB_HOOKS_JS = r"""
let LAST_HOOK_OP_ID = '';

function renderHooks(hk) {
  if (!hk) return;
  const tot = hk.total_hooks ?? 0;
  const act = hk.active_hooks ?? 0;
  const pCnt = hk.plugin_count ?? 0;
  const conflicts = hk.official_telemetry_conflicts || {};
  const conflictKeys = Object.keys(conflicts);
  const elAct = document.getElementById('hk-kpi-active');
  if (elAct) elAct.textContent = `${act} / ${tot} active`;
  const elPlg = document.getElementById('hk-kpi-plugins');
  if (elPlg) elPlg.textContent = `${pCnt} plugin(s)`;
  const elCnf = document.getElementById('hk-kpi-conflicts');
  if (elCnf) elCnf.textContent = `${conflictKeys.length} host guard(s)`;

  const banner = document.getElementById('hooks-conflict-banner');
  if (banner) {
    banner.innerHTML = conflictKeys.map(h =>
      `<div class="kv-row"><span>${pill('SEALED', h)} ${esc(conflicts[h])}</span><span class="muted">Auto-skipping duplicate telemetry export on ${esc(h)}</span></div>`
    ).join('');
  }

  const listEl = document.getElementById('hooks-plugin-list');
  if (!listEl) return;
  listEl.innerHTML = (hk.plugins || []).map(p => {
    const rows = (p.hooks || []).map(h => {
      const evBadges = (h.events || []).map(ev => `<span class="pill pill-muted">${esc(ev)}</span>`).join(' ');
      const hostChecks = (h.available_hosts || []).map(host => {
        const checked = (h.hosts || []).includes(host) ? 'checked' : '';
        const conflictMsg = (h.official_conflicts || {})[host];
        const warnTag = conflictMsg ? ' title="' + esc(conflictMsg) + '"' : '';
        return `<label class="check-row" style="display:inline-flex;margin:0 8px 0 0;padding:2px 6px"${warnTag}><input type="checkbox" ${checked} onchange='toggleHookHost(${JSON.stringify(h.hook_id)}, ${JSON.stringify(host)}, this.checked, ${JSON.stringify(h.hosts || [])}, this)'> <span class="mono" style="font-size:11.5px">${esc(host)}${conflictMsg ? '*' : ''}</span></label>`;
      }).join('');
      const stPill = h.effective_enabled ? pill('OK', 'ACTIVE') : pill('OFF', 'DISABLED');
      return `<div class="kv-row" style="align-items:flex-start;flex-direction:column;gap:6px;padding:10px 0">
        <div style="display:flex;justify-content:space-between;width:100%;align-items:center;gap:10px;flex-wrap:wrap">
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
            <label class="switch" title="Toggle ${esc(h.hook_id)}"><input type="checkbox" ${h.enabled ? 'checked' : ''} onchange='toggleSingleHook(${JSON.stringify(h.hook_id)}, this.checked, this)'><span class="slider"></span></label>
            <strong class="mono">${esc(h.slug)}</strong>
            ${evBadges}
            ${h.is_telemetry ? pill('SEALED', 'Telemetry') : ''}
          </div>
          <div>${stPill}</div>
        </div>
        <div class="muted" style="font-size:12.5px">${esc(h.summary)}</div>
        <div style="display:flex;flex-wrap:wrap;align-items:center;gap:4px"><span class="muted" style="font-size:11.5px;margin-right:4px">Target hosts:</span>${hostChecks}</div>
      </div>`;
    }).join('');

    const rbBtn = LAST_HOOK_OP_ID ? `<button class="btn" onclick='rollbackHooks(${JSON.stringify(LAST_HOOK_OP_ID)}, this)'>Rollback Last (${esc(LAST_HOOK_OP_ID)})</button>` : '';
    return `<div class="skill-item ${p.enabled ? '' : 'off'}">
      <div class="skill-head">
        <div class="skill-meta">
          <label class="switch" title="Master toggle for ${esc(p.plugin)} hooks"><input type="checkbox" ${p.enabled ? 'checked' : ''} onchange='togglePluginHooks(${JSON.stringify(p.plugin)}, this.checked, this)'><span class="slider"></span></label>
          <span class="skill-name">${esc(p.plugin)}</span>
          <span class="pill pill-muted">v${esc(p.version)}</span>
          ${pill(p.enabled ? 'OK' : 'OFF', `${p.active_hook_count}/${p.total_hook_count} active`)}
        </div>
        <div class="btn-row" style="margin-top:0">
          <button class="btn" onclick='previewHooksDiff(${JSON.stringify(p.plugin)}, this)'>Diff</button>
          ${rbBtn}
        </div>
      </div>
      <div style="margin-top:8px">${rows}</div>
    </div>`;
  }).join('') || '<div class="muted">No installed plugins with lifecycle hooks discovered.</div>';
}

async function togglePluginHooks(plugin, enabled, cb) {
  if (cb) cb.disabled = true;
  const r = await apiPost('/api/hooks/toggle', { plugin, enabled });
  if (cb) cb.disabled = false;
  if (r.passed) {
    if (r.projection?.op_id) LAST_HOOK_OP_ID = r.projection.op_id;
    notify(`${plugin} hooks ${enabled ? 'enabled' : 'disabled'} across configured hosts.`);
  }
}

async function toggleSingleHook(hookId, enabled, cb) {
  if (cb) cb.disabled = true;
  const r = await apiPost('/api/hooks/toggle', { hook_id: hookId, enabled });
  if (cb) cb.disabled = false;
  if (r.passed) {
    if (r.projection?.op_id) LAST_HOOK_OP_ID = r.projection.op_id;
    notify(`${hookId} ${enabled ? 'enabled' : 'disabled'} and projected.`);
  }
}

async function toggleHookHost(hookId, host, isChecked, currentHosts, cb) {
  if (cb) cb.disabled = true;
  const set = new Set(currentHosts || []);
  if (isChecked) set.add(host); else set.delete(host);
  const r = await apiPost('/api/hooks/toggle', { hook_id: hookId, hosts: [...set] });
  if (cb) cb.disabled = false;
  if (r.passed) {
    if (r.projection?.op_id) LAST_HOOK_OP_ID = r.projection.op_id;
    notify(`Updated ${hookId} target hosts.`);
  }
}

async function previewHooksDiff(plugin, btn) {
  const r = await apiPost('/api/hooks/diff', { plugin: plugin || null }, btn);
  if (r.passed) showDiffModal(plugin ? `Hook Diff: ${plugin}` : 'Hook Diff: All Plugins', r.lines || []);
}

async function applyAllHooks(btn) {
  const r = await apiPost('/api/hooks/apply', {}, btn);
  if (r.passed) {
    if (r.op_id) LAST_HOOK_OP_ID = r.op_id;
    notify(`Projected hooks across ${(r.updated_targets || []).length} host manifest(s) (backup ${r.op_id}).`);
  }
}

async function rollbackHooks(opId, btn) {
  const r = await apiPost('/api/hooks/rollback', { op_id: opId }, btn);
  if (r.passed) {
    LAST_HOOK_OP_ID = '';
    notify(`Restored ${(r.restored || []).length} host file(s) from backup ${opId}.`);
  }
}
"""
