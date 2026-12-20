"""Responsibility: CSS custom properties and responsive stylesheet grounded in docs/design/DESIGN.md tokens for the local Web Console.
Public interface:
`-- WEB_CONSOLE_CSS
"""

from __future__ import annotations

WEB_CONSOLE_CSS = """
:root {
  --surface: #0b1120;
  --surface-elevated: #111827;
  --surface-input: #1e293b;
  --border: #334155;
  --border-focus: #38bdf8;
  --text-primary: #f8fafc;
  --text-muted: #94a3b8;
  --accent: #38bdf8;
  --accent-hover: #0ea5e9;
  --healthy: #22c55e;
  --warning: #f59e0b;
  --error: #ef4444;
  --diff-added: #4ade80;
  --diff-removed: #f87171;
  --sealed: #a78bfa;
  --radius-card: 12px;
  --radius-control: 8px;
  --radius-pill: 9999px;
  --font-sans: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
  --font-mono: "JetBrains Mono", "Cascadia Mono", "SF Mono", Consolas, monospace;
}
*, *::before, *::after { box-sizing: border-box; }
body {
  margin: 0; background: var(--surface); color: var(--text-primary);
  font-family: var(--font-sans); font-size: 14px; line-height: 1.45;
  min-height: 100vh;
}
.topbar {
  position: sticky; top: 0; z-index: 20;
  background: rgba(11, 17, 32, 0.92); backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--border);
  padding: 14px 24px; display: flex; align-items: center; justify-content: space-between; gap: 16px;
}
.brand { display: flex; align-items: center; gap: 12px; font-size: 18px; font-weight: 600; }
.brand-ver { font-family: var(--font-mono); font-size: 12px; color: var(--text-muted); background: var(--surface-input); padding: 2px 8px; border-radius: var(--radius-pill); }
.top-actions { display: flex; align-items: center; gap: 10px; }
.shell { max-width: 1240px; margin: 0 auto; padding: 20px 24px 48px; }
.tablist {
  display: flex; gap: 8px; flex-wrap: wrap;
  background: var(--surface-elevated); border: 1px solid var(--border);
  padding: 6px; border-radius: var(--radius-card); margin-bottom: 22px;
}
.tab-btn {
  appearance: none; border: 1px solid transparent; background: transparent;
  color: var(--text-muted); font-family: var(--font-sans); font-size: 13.5px; font-weight: 600;
  padding: 9px 16px; border-radius: var(--radius-control); cursor: pointer;
  transition: all 150ms cubic-bezier(0.16, 1, 0.3, 1);
}
.tab-btn:hover { color: var(--text-primary); background: rgba(56, 189, 248, 0.08); }
.tab-btn[aria-selected="true"] {
  color: #06131f; background: var(--accent); border-color: var(--accent);
}
.tab-panel { display: none; }
.tab-panel.active { display: block; }
.grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; margin-bottom: 20px; }
@media (max-width: 900px) { .grid-2 { grid-template-columns: 1fr; } }
.card {
  background: var(--surface-elevated); border: 1px solid var(--border);
  border-radius: var(--radius-card); padding: 20px;
}
.card-header {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  margin-bottom: 14px; padding-bottom: 10px; border-bottom: 1px solid rgba(51, 65, 85, 0.6);
}
.card-title { margin: 0; font-size: 15px; font-weight: 600; letter-spacing: 0.01em; }
.pill {
  display: inline-flex; align-items: center; gap: 5px;
  font-family: var(--font-mono); font-size: 11.5px; font-weight: 600;
  padding: 2px 9px; border-radius: var(--radius-pill); border: 1px solid transparent;
}
.pill-ok { color: var(--healthy); background: rgba(34, 197, 94, 0.12); border-color: rgba(34, 197, 94, 0.35); }
.pill-warn { color: var(--warning); background: rgba(245, 158, 11, 0.12); border-color: rgba(245, 158, 11, 0.35); }
.pill-err { color: var(--error); background: rgba(239, 68, 68, 0.12); border-color: rgba(239, 68, 68, 0.35); }
.pill-sealed { color: var(--sealed); background: rgba(167, 139, 250, 0.14); border-color: rgba(167, 139, 250, 0.38); }
.pill-muted { color: var(--text-muted); background: rgba(148, 163, 184, 0.1); border-color: rgba(148, 163, 184, 0.25); }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 9px 8px; border-bottom: 1px solid rgba(51, 65, 85, 0.5); }
th { color: var(--text-muted); font-weight: 600; font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; }
tr.selectable { cursor: pointer; }
tr.selectable:hover, tr.selected-row { background: rgba(56, 189, 248, 0.09); }
.mono { font-family: var(--font-mono); font-size: 12.5px; word-break: break-all; }
.muted { color: var(--text-muted); }
.field { margin-bottom: 12px; }
.field label { display: block; font-size: 12.5px; font-weight: 500; color: var(--text-muted); margin-bottom: 5px; }
input[type="text"], input[type="password"], input[type="url"], select {
  width: 100%; background: var(--surface-input); color: var(--text-primary);
  border: 1px solid var(--border); border-radius: var(--radius-control);
  padding: 8px 11px; font-family: var(--font-mono); font-size: 13px;
}
input:focus-visible, select:focus-visible, button:focus-visible {
  outline: 2px solid var(--border-focus); outline-offset: 1px;
}
.path-input-wrap {
  display: flex; align-items: stretch; width: 100%;
  background: var(--surface-input); border: 1px solid var(--border);
  border-radius: var(--radius-control); overflow: hidden;
  transition: border-color 150ms cubic-bezier(0.16, 1, 0.3, 1);
}
.path-input-wrap:focus-within {
  outline: 2px solid var(--border-focus); outline-offset: 1px; border-color: var(--border-focus);
}
.path-input-wrap input[type="text"] {
  border: none; border-radius: 0; background: transparent; flex: 1; min-width: 0; outline: none;
}
.path-browse-btn {
  appearance: none; display: inline-flex; align-items: center; gap: 6px;
  border: none; border-left: 1px solid var(--border);
  background: rgba(56, 189, 248, 0.1); color: var(--accent);
  font-family: var(--font-sans); font-size: 12.5px; font-weight: 600;
  padding: 0 12px; cursor: pointer; white-space: nowrap;
  transition: background 150ms cubic-bezier(0.16, 1, 0.3, 1);
}
.path-browse-btn:hover:not(:disabled) { background: rgba(56, 189, 248, 0.22); color: var(--text-primary); }
.path-browse-btn:disabled { opacity: 0.55; cursor: wait; }
.dir-list { max-height: 300px; overflow: auto; border: 1px solid var(--border); border-radius: var(--radius-control); margin-top: 10px; }
.dir-item { display: flex; justify-content: space-between; align-items: center; padding: 8px 12px; border-bottom: 1px solid rgba(51,65,85,0.45); cursor: pointer; font-family: var(--font-mono); font-size: 12.5px; }
.dir-item:hover { background: rgba(56, 189, 248, 0.12); }
.check-row { display: flex; align-items: center; gap: 8px; margin: 7px 0; font-size: 13.5px; cursor: pointer; }
.btn-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.btn {
  appearance: none; border: 1px solid var(--border); background: var(--surface-input);
  color: var(--text-primary); font-family: var(--font-sans); font-size: 13px; font-weight: 600;
  padding: 7px 13px; border-radius: var(--radius-control); cursor: pointer;
  transition: all 150ms cubic-bezier(0.16, 1, 0.3, 1);
}
.btn:hover:not(:disabled) { border-color: var(--accent); color: var(--accent); }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary { background: var(--accent); border-color: var(--accent); color: #051320; }
.btn-primary:hover:not(:disabled) { background: var(--accent-hover); border-color: var(--accent-hover); color: #051320; }
.btn-danger:hover:not(:disabled) { border-color: var(--error); color: var(--error); }
.kv-row { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 8px 0; border-bottom: 1px solid rgba(51, 65, 85, 0.45); }
.kv-row:last-child { border-bottom: none; }
.progress-track { width: 100%; height: 10px; background: var(--surface-input); border-radius: var(--radius-pill); overflow: hidden; margin: 10px 0 14px; border: 1px solid var(--border); }
.progress-bar { height: 100%; background: linear-gradient(90deg, var(--accent), var(--healthy)); transition: width 250ms ease; }
.toast {
  position: fixed; bottom: 20px; right: 24px; z-index: 50; max-width: 460px;
  background: var(--surface-elevated); border: 1px solid var(--accent);
  padding: 12px 16px; border-radius: var(--radius-control); box-shadow: 0 12px 32px rgba(0,0,0,0.45);
  display: none; font-size: 13px;
}
.toast.visible { display: block; }
dialog {
  background: var(--surface-elevated); color: var(--text-primary);
  border: 1px solid var(--border); border-radius: var(--radius-card);
  width: min(780px, 92vw); padding: 20px; box-shadow: 0 24px 60px rgba(0,0,0,0.65);
}
dialog::backdrop { background: rgba(5, 10, 20, 0.75); }
.diff-box {
  background: #070b14; border: 1px solid var(--border); border-radius: var(--radius-control);
  padding: 12px; font-family: var(--font-mono); font-size: 12.5px; max-height: 360px; overflow: auto; white-space: pre-wrap;
}
.diff-add { color: var(--diff-added); }
.diff-del { color: var(--diff-removed); }
.kpi-strip { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-bottom: 18px; }
@media (max-width: 780px) { .kpi-strip { grid-template-columns: 1fr; } }
.kpi-box { background: rgba(30, 41, 59, 0.55); border: 1px solid var(--border); border-radius: var(--radius-control); padding: 12px 16px; }
.kpi-val { font-family: var(--font-mono); font-size: 20px; font-weight: 700; color: var(--text-primary); }
.kpi-lbl { font-size: 12px; color: var(--text-muted); margin-top: 2px; }
.switch { position: relative; display: inline-block; width: 42px; height: 23px; flex-shrink: 0; }
.switch input { opacity: 0; width: 0; height: 0; }
.slider {
  position: absolute; cursor: pointer; inset: 0; background: var(--surface-input);
  border: 1px solid var(--border); border-radius: var(--radius-pill);
  transition: all 150ms cubic-bezier(0.16, 1, 0.3, 1);
}
.slider::before {
  content: ""; position: absolute; height: 15px; width: 15px; left: 3px; bottom: 3px;
  background: var(--text-muted); border-radius: 50%; transition: all 150ms cubic-bezier(0.16, 1, 0.3, 1);
}
.switch input:checked + .slider { background: rgba(34, 197, 94, 0.25); border-color: var(--healthy); }
.switch input:checked + .slider::before { transform: translateX(19px); background: var(--healthy); }
.switch input:focus-visible + .slider { outline: 2px solid var(--border-focus); outline-offset: 2px; }
.skill-list { display: flex; flex-direction: column; gap: 10px; }
.skill-item {
  background: rgba(30, 41, 59, 0.35); border: 1px solid rgba(51, 65, 85, 0.75);
  border-radius: var(--radius-control); padding: 13px 16px;
  transition: border-color 150ms cubic-bezier(0.16, 1, 0.3, 1), opacity 150ms ease;
}
.skill-item:hover { border-color: rgba(56, 189, 248, 0.55); }
.skill-item.off { opacity: 0.65; background: rgba(15, 23, 42, 0.45); }
.skill-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.skill-meta { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.skill-name { font-family: var(--font-mono); font-size: 14px; font-weight: 700; color: var(--text-primary); }
.skill-desc { margin-top: 7px; padding-left: 52px; color: var(--text-muted); font-size: 13.5px; line-height: 1.55; max-width: 960px; }
@media (max-width: 640px) { .skill-desc { padding-left: 0; } }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition: none !important; } }
"""
