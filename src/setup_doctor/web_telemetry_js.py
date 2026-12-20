"""Responsibility: Client-side JavaScript handlers for Tab 4 Telemetry & Stores, sealed Langfuse MCP controls, and turn backfill.
Public interface:
`-- WEB_TELEMETRY_JS
"""

from __future__ import annotations

WEB_TELEMETRY_JS = """
function renderTelemetry(tel) {
  document.getElementById('tel-opt-pill').innerHTML = pill(tel.opt_in_enabled ? 'OK' : 'OFF', tel.opt_in_enabled ? 'Opt-In: ENABLED' : 'Opt-In: DISABLED');
  const rules = tel.capture_rules || {};
  const watched = rules.watch_plugins || [];
  const whenSel = document.getElementById('rule-when');
  if (whenSel && !whenSel.dataset.touched) whenSel.value = rules.configured ? (rules.when || 'plugin-used') : 'plugin-used';
  const detSel = document.getElementById('rule-detail');
  if (detSel && !detSel.dataset.touched) detSel.value = rules.capture_detail || 'debug';
  const exclInp = document.getElementById('rule-exclude-paths');
  if (exclInp && !exclInp.dataset.touched) exclInp.value = (rules.exclude_paths || []).join(', ');
  const ruleBadge = document.getElementById('badge-capture-rules');
  if (ruleBadge) {
    const modeLbl = (rules.when || 'all-turns').toUpperCase();
    const detLbl = (rules.capture_detail || 'debug').toUpperCase();
    const targetLbl = watched.length ? `${modeLbl} (${detLbl}): ${watched.join(', ')}` : (rules.configured ? `${modeLbl} (${detLbl}): ALL PLUGINS` : `ALL TURNS (${detLbl})`);
    ruleBadge.innerHTML = pill(rules.configured ? 'OK' : 'WARN', targetLbl);
  }
  const pluginsBox = document.getElementById('tel-watch-plugins');
  if (pluginsBox && !pluginsBox.dataset.touched) {
    const plugins = tel.installed_plugins || [];
    pluginsBox.innerHTML = plugins.map(p => `
      <label class="check-row">
        <input type="checkbox" class="tel-watch-plugin-cb" value="${esc(p.name)}" ${watched.includes(p.name) ? 'checked' : ''} onchange="document.getElementById('tel-watch-plugins').dataset.touched='1'">
        <span><strong>${esc(p.name)}</strong></span>
        <span class="mono muted" style="flex:1">${p.skill_count} skill(s): ${esc((p.skills || []).slice(0, 4).join(', '))}${(p.skills || []).length > 4 ? '...' : ''}</span>
      </label>`).join('') || '<div class="muted">No installed plugins detected yet.</div>';
  }

  const byId = Object.fromEntries((tel.sinks || []).map(s => [s.id, s]));
  ['langfuse', 'posthog', 'otlp'].forEach(id => {
    const s = byId[id] || {};
    const badgeEl = document.getElementById(`badge-${id}`);
    if (badgeEl) badgeEl.innerHTML = s.configured ? pill('SEALED', s.masked_auth) : pill('OFF', 'Not Configured');
    const urlEl = document.getElementById(`url-${id}`);
    if (urlEl && !urlEl.dataset.touched && s.url && !s.url.startsWith('(')) urlEl.value = s.url;
  });

  const lfMcp = tel.langfuse_mcp || {};
  const cbMcp = document.getElementById('cb-lf-mcp');
  if (cbMcp && !cbMcp.dataset.touched) cbMcp.checked = lfMcp.enabled !== false;
  const cbDocs = document.getElementById('cb-lf-docs-mcp');
  if (cbDocs && !cbDocs.dataset.touched) cbDocs.checked = lfMcp.docs_enabled !== false;
  const tsInp = document.getElementById('inp-lf-toolsets');
  if (tsInp && !tsInp.dataset.touched) tsInp.value = lfMcp.toolsets || '';

  const lfSkill = tel.companion_skills?.langfuse || {};
  const lfBadge = document.getElementById('badge-lf-skill');
  if (lfBadge) {
    if (lfSkill.has_duplicates) lfBadge.innerHTML = pill('WARN', 'DUPLICATE COPIES');
    else if (lfSkill.installed) lfBadge.innerHTML = pill('OK', lfSkill.migrate_skill_installed ? 'INSTALLED (2/2)' : 'INSTALLED (1/2)');
    else lfBadge.innerHTML = pill('OFF', 'OPTIONAL');
  }
  const chLbl = document.getElementById('lbl-lf-channel');
  if (chLbl && lfSkill.active_channels?.length) {
    chLbl.textContent = `Active via: ${lfSkill.active_channels.join(', ')}`;
  }
  const dedupeBtn = document.getElementById('btn-dedupe-lf');
  if (dedupeBtn) dedupeBtn.style.display = lfSkill.has_duplicates ? 'inline-flex' : 'none';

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
  const matching = bf.matching_pending ?? pend;
  const matchCb = document.getElementById('bf-match-only');
  if (matchCb && !matchCb.dataset.touched) matchCb.checked = Boolean(bf.rules_filter_active);
  const useMatch = matchCb ? matchCb.checked : Boolean(bf.rules_filter_active);
  const pct = tot > 0 ? Math.round((done / tot) * 100) : 0;
  document.getElementById('bf-bar').style.width = `${pct}%`;
  const quotaHint = bf.quota_notice ? ` · ${bf.quota_notice}` : '';
  document.getElementById('bf-caption').textContent = `${done} / ${tot} exported (${pend} pending, ${matching} matching Capture Rules)${quotaHint}`;
  const targetCount = useMatch ? matching : pend;
  document.getElementById('btn-export').textContent = targetCount > 0 ? `Export ${targetCount} ${useMatch ? 'Matching' : 'Pending'} Transcript(s)` : 'No Matching Pending Transcripts';
  document.getElementById('bf-tbody').innerHTML = Object.entries(bf.sources || {}).map(([name, c]) =>
    `<tr><td><strong>${esc(name)}</strong></td><td class="mono">${c.found}</td><td class="mono">${c.watermarked}</td><td class="mono">${c.pending}</td><td class="mono">${c.matching ?? c.pending}</td><td>${pill('SEALED', 'STRICT')}</td></tr>`
  ).join('');
}

async function saveCaptureRules(btn) {
  const whenVal = document.getElementById('rule-when').value;
  const detailEl = document.getElementById('rule-detail');
  const detailVal = detailEl ? detailEl.value : 'debug';
  const watchPlugins = [...document.querySelectorAll('.tel-watch-plugin-cb:checked')].map(el => el.value);
  const rawExcl = document.getElementById('rule-exclude-paths').value;
  const excludePaths = rawExcl.split(/[,\\n]+/).map(s => s.trim()).filter(Boolean);
  ['rule-when', 'rule-detail', 'rule-exclude-paths', 'tel-watch-plugins', 'bf-match-only'].forEach(id => {
    const el = document.getElementById(id); if (el) delete el.dataset.touched;
  });
  const r = await apiPost('/api/telemetry/configure-rules', { when: whenVal, capture_detail: detailVal, watch_plugins: watchPlugins, exclude_paths: excludePaths }, btn);
  if (r.passed) notify(`Saved Capture Rules (${whenVal}, ${detailVal}${watchPlugins.length ? ': ' + watchPlugins.join(', ') : ''}).`);
}

async function pickExcludedDirectory(btn) {
  const inp = document.getElementById('rule-exclude-paths');
  const prev = inp ? inp.value.trim() : '';
  const tmpId = 'rule-exclude-tmp-holder';
  let holder = document.getElementById(tmpId);
  if (!holder) { holder = document.createElement('input'); holder.type = 'hidden'; holder.id = tmpId; document.body.appendChild(holder); }
  holder.value = '';
  await pickDirectory(tmpId, btn);
  if (holder.value && inp) {
    const parts = prev ? prev.split(/[,\\n]+/).map(s => s.trim()).filter(Boolean) : [];
    if (!parts.includes(holder.value)) parts.push(holder.value);
    inp.value = parts.join(', ');
    inp.dataset.touched = '1';
  }
}

function parseLangfusePaste(el) {
  const raw = el.value || '';
  if (!raw.includes('LANGFUSE_') && !/sk-lf-[A-Za-z0-9-]{16,}/.test(raw)) return;
  const isMasked = v => /[\\u2022\\u2026]|\\*\\*\\*|\\.\\.\\./.test(v);
  const kv = {};
  raw.split(/\\r?\\n/).forEach(ln => {
    const m = ln.match(/^\\s*(?:export\\s+|\\$env:)?([A-Za-z_][A-Za-z0-9_]*)\\s*=\\s*(.+?)\\s*$/);
    if (!m) return;
    const val = m[2].trim().replace(/^(['"])(.*)\\1$/, '$2').trim();
    if (val && !isMasked(val)) kv[m[1].toUpperCase()] = val;
  });
  const url = kv.LANGFUSE_BASE_URL || kv.LANGFUSE_HOST || '';
  const pk = kv.LANGFUSE_PUBLIC_KEY || '';
  let sk = kv.LANGFUSE_SECRET_KEY || '';
  if (!sk) { const mSk = raw.match(/\\b(sk-lf-[A-Za-z0-9-]{16,})\\b/); if (mSk && !isMasked(mSk[1])) sk = mSk[1]; }
  if (url) { const u = document.getElementById('url-langfuse'); u.value = url; u.dataset.touched = '1'; }
  if (pk) document.getElementById('pk-langfuse').value = pk;
  if (sk) document.getElementById('sk-langfuse').value = sk;
  if (pk || sk) { el.value = ''; notify('Parsed Langfuse block; click Seal & Save Langfuse to encrypt and wire MCP.'); }
}

async function installLangfuseSkill(btn) {
  const hosts = [...document.querySelectorAll('.tel-host-cb:checked')].map(el => el.value);
  const targetHosts = hosts.length ? hosts : ['antigravity', 'claude-code', 'codex', 'cursor'];
  const r = await apiPost('/api/telemetry/install-langfuse-skill', { hosts: targetHosts }, btn);
  if (r.passed) notify(`Synced official Langfuse skills (${r.channel || 'npx'}) and pruned ${(r.pruned_duplicate_hosts || []).length} duplicate copy(s).`);
}

async function dedupeLangfuseSkill(btn) {
  const r = await apiPost('/api/telemetry/install-langfuse-skill', { dedupe_only: true }, btn);
  if (r.passed) notify(`Pruned ${(r.pruned_hosts || []).length} duplicate Langfuse projection(s) with backup.`);
}

async function saveSink(sink, btn) {
  const body = { sink, url: document.getElementById(`url-${sink}`).value.trim() };
  if (sink === 'langfuse') {
    body.public_key = document.getElementById('pk-langfuse').value.trim();
    body.secret_key = document.getElementById('sk-langfuse').value.trim();
    body.env_block = document.getElementById('env-langfuse').value.trim();
    const cbMcp = document.getElementById('cb-lf-mcp');
    const cbDocs = document.getElementById('cb-lf-docs-mcp');
    const tsInp = document.getElementById('inp-lf-toolsets');
    body.enable_mcp = cbMcp ? Boolean(cbMcp.checked) : true;
    body.enable_docs_mcp = cbDocs ? Boolean(cbDocs.checked) : true;
    body.mcp_toolsets = tsInp ? tsInp.value.trim() : '';
  } else {
    body.api_key = document.getElementById(`ak-${sink}`).value.trim();
  }
  const r = await apiPost('/api/telemetry/configure-sink', body, btn);
  if (r.passed) {
    ['env-langfuse', 'sk-langfuse', 'ak-posthog', 'ak-otlp'].forEach(id => { const el = document.getElementById(id); if (el) el.value = ''; });
    ['cb-lf-mcp', 'cb-lf-docs-mcp', 'inp-lf-toolsets'].forEach(id => { const el = document.getElementById(id); if (el) delete el.dataset.touched; });
    const mcpMsg = (r.mcp_wired_hosts && r.mcp_wired_hosts.length) ? ` and wired MCP across ${r.mcp_wired_hosts.join(', ')}` : '';
    notify(`Sealed ${sink} credentials with AES-256-GCM${mcpMsg}.`);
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
  if (r.passed) notify('All configured OTLP and Langfuse MCP endpoints responded HTTP 2xx.');
}

async function wireHooks(previewOnly, btn) {
  const hosts = [...document.querySelectorAll('.tel-host-cb:checked')].map(el => el.value);
  const r = await apiPost('/api/telemetry/hooks', { action: previewOnly ? 'diff' : 'apply', hosts }, btn);
  if (previewOnly) {
    const lines = Object.entries(r.diffs || {}).flatMap(([h, d]) => [`=== ${h} ===`, ...String(d).split('\\n')]);
    showDiffModal('Dry-Run Telemetry Hook Merge Preview', lines);
  } else if (r.passed) {
    notify(`Wired hooks for ${(r.wired_hosts || []).join(', ')} (op_id: ${r.op_id}).`);
  }
}

async function runBackfill(btn, sampleLimit) {
  const matchCb = document.getElementById('bf-match-only');
  const onlyMatching = matchCb ? Boolean(matchCb.checked) : null;
  const payload = { only_matching: onlyMatching };
  if (sampleLimit) payload.sample_limit = sampleLimit;
  const r = await apiPost('/api/telemetry/export', payload, btn);
  if (r.passed) {
    const urlPart = r.langfuse_traces_url ? ` Inspect at ${r.langfuse_traces_url}` : '';
    notify(`Exported ${r.exported_turns ?? r.exported_files} turn(s) across ${r.exported_files} transcript(s); skipped ${r.skipped_watermarked} watermarked.${urlPart}`);
  }
}
"""
