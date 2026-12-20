"""Responsibility: Style 2 Primer Zinc + Nyssa Red (#cc0000) light/dark theme stylesheet matching nyssa-ai-site Admin Portal.
Public interface:
`-- WEB_CONSOLE_CSS
"""

from __future__ import annotations

WEB_CONSOLE_CSS = """
:root {
  --canvas-default: #ffffff;
  --canvas-subtle: #f4f4f5;
  --canvas-inset: #e4e4e7;
  --canvas-overlay: #ffffff;
  --canvas-control: #ffffff;
  --canvas-hover: #f4f4f5;
  --canvas-backdrop: rgba(0, 0, 0, 0.5);
  --fg-default: #18181b;
  --fg-muted: #52525b;
  --fg-subtle: #71717a;
  --fg-on-emphasis: #ffffff;
  --accent-emphasis: #cc0000;
  --accent-emphasis-hover: #a30000;
  --accent-emphasis-active: #800000;
  --accent-fg: #cc0000;
  --accent-subtle: #fff1f2;
  --border-default: #d4d4d8;
  --border-muted: #e4e4e7;
  --border-control: #71717a;
  --border-control-hover: #18181b;
  --focus-ring: #cc0000;
  --success-emphasis: #16a34a;
  --success-subtle: #f0fdf4;
  --warning-emphasis: #ea580c;
  --warning-subtle: #fff7ed;
  --danger-emphasis: #cc0000;
  --danger-subtle: #fef2f2;
  --error: var(--danger-emphasis);
  --accent: var(--accent-emphasis);
  --healthy: var(--success-emphasis);
  --radius-surface: 8px;
  --radius-control: 4px;
  --radius-pill: 9999px;
  --shadow-overlay: 0 10px 25px -5px rgba(0, 0, 0, 0.12), 0 8px 10px -6px rgba(0, 0, 0, 0.08);
  --font-sans: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  --font-mono: "JetBrains Mono", "Cascadia Mono", "SF Mono", Consolas, monospace;
}
.dark {
  --canvas-default: #09090b;
  --canvas-subtle: #18181b;
  --canvas-inset: #27272a;
  --canvas-overlay: #18181b;
  --canvas-control: #18181b;
  --canvas-hover: #27272a;
  --canvas-backdrop: rgba(0, 0, 0, 0.75);
  --fg-default: #fafafa;
  --fg-muted: #a1a1aa;
  --fg-subtle: #71717a;
  --fg-on-emphasis: #ffffff;
  --accent-emphasis: #cc0000;
  --accent-emphasis-hover: #e60000;
  --accent-emphasis-active: #ff1a1a;
  --accent-fg: #ff4d4d;
  --accent-subtle: #2d0000;
  --border-default: #27272a;
  --border-muted: #1e1e24;
  --border-control: #3f3f46;
  --border-control-hover: #71717a;
  --focus-ring: #ff4d4d;
  --success-emphasis: #22c55e;
  --success-subtle: #052e16;
  --warning-emphasis: #f97316;
  --warning-subtle: #431407;
  --danger-emphasis: #ef4444;
  --danger-subtle: #450a0a;
  --shadow-overlay: 0 10px 25px -5px rgba(0, 0, 0, 0.55), 0 8px 10px -6px rgba(0, 0, 0, 0.5);
}
*, *::before, *::after { box-sizing: border-box; }
::selection { background-color: var(--accent-emphasis); color: var(--fg-on-emphasis); }
body {
  margin: 0; background: var(--canvas-default); color: var(--fg-default);
  font-family: var(--font-sans); font-size: 14px; line-height: 1.5;
  -webkit-font-smoothing: antialiased; min-height: 100vh; transition: background-color 150ms ease, color 150ms ease;
}
h1, h2, h3 { letter-spacing: -0.025em; font-weight: 600; margin: 0; }
code {
  font-family: var(--font-mono); font-size: 12px; color: var(--accent-fg);
  background: var(--canvas-inset); padding: 1px 5px; border-radius: var(--radius-control);
}
.topbar {
  position: sticky; top: 0; z-index: 30; min-height: 64px;
  background: var(--canvas-default); border-bottom: 1px solid var(--border-default);
  padding: 10px 24px; display: flex; align-items: center; justify-content: space-between; gap: 16px;
}
.brand { display: flex; align-items: center; gap: 12px; min-width: 0; flex-wrap: wrap; }
.brand-lockup {
  display: inline-flex; align-items: center; gap: 10px;
  font-size: 19px; font-weight: 650; letter-spacing: -0.035em; color: var(--fg-default);
}
.crumbs { display: inline-flex; align-items: center; gap: 7px; font-size: 12.5px; color: var(--fg-muted); }
.crumb-sep { color: var(--fg-subtle); }
.crumb-active { color: var(--fg-default); font-weight: 500; }
.brand-ver {
  font-family: var(--font-mono); font-size: 11.5px; color: var(--fg-muted);
  background: var(--canvas-subtle); border: 1px solid var(--border-default);
  padding: 2px 8px; border-radius: var(--radius-control);
}
.top-actions { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.subbar {
  background: var(--canvas-subtle); border-bottom: 1px solid var(--border-default);
  padding: 0 24px;
}
.tablist {
  max-width: 1200px; margin: 0 auto; display: flex; gap: 4px; flex-wrap: wrap;
}
.tab-btn {
  appearance: none; border: none; border-bottom: 2px solid transparent; background: transparent;
  color: var(--fg-muted); font-family: var(--font-sans); font-size: 13.5px; font-weight: 500;
  padding: 12px 16px 10px; cursor: pointer; transition: color 150ms ease, border-color 150ms ease, background 150ms ease;
}
.tab-btn:hover { color: var(--fg-default); background: var(--canvas-hover); }
.tab-btn[aria-selected="true"] {
  color: var(--fg-default); font-weight: 600; border-bottom-color: var(--accent-emphasis);
}
.shell { max-width: 1200px; margin: 0 auto; padding: 24px 24px 56px; }
.tab-panel { display: none; }
.tab-panel.active { display: block; }
.grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; margin-bottom: 20px; }
@media (max-width: 900px) { .grid-2 { grid-template-columns: 1fr; } }
.card {
  background: var(--canvas-subtle); border: 1px solid var(--border-default);
  border-radius: var(--radius-surface); padding: 22px;
}
.card-header {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  margin-bottom: 16px; padding-bottom: 12px; border-bottom: 1px solid var(--border-default);
}
.card-title { font-size: 15px; font-weight: 600; color: var(--fg-default); }
.pill {
  display: inline-flex; align-items: center; gap: 5px;
  font-family: var(--font-mono); font-size: 11.5px; font-weight: 500;
  padding: 3px 8px; border-radius: var(--radius-control); border: 1px solid transparent;
}
.pill-ok { color: var(--success-emphasis); background: var(--success-subtle); border-color: rgba(22, 163, 74, 0.35); }
.pill-warn { color: var(--warning-emphasis); background: var(--warning-subtle); border-color: rgba(234, 88, 12, 0.35); }
.pill-err { color: var(--danger-emphasis); background: var(--danger-subtle); border-color: rgba(204, 0, 0, 0.35); }
.pill-sealed { color: var(--accent-fg); background: var(--accent-subtle); border-color: rgba(204, 0, 0, 0.3); }
.pill-muted { color: var(--fg-muted); background: var(--canvas-default); border-color: var(--border-default); }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 9px 8px; border-bottom: 1px solid var(--border-default); }
th { color: var(--fg-subtle); font-weight: 600; font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.04em; }
.mono { font-family: var(--font-mono); font-size: 12.5px; word-break: break-all; }
.muted { color: var(--fg-muted); }
.field { margin-bottom: 13px; }
.field label { display: block; font-size: 12.5px; font-weight: 500; color: var(--fg-muted); margin-bottom: 5px; }
input[type="text"], input[type="password"], input[type="url"], select, textarea {
  width: 100%; background: var(--canvas-control); color: var(--fg-default);
  border: 1px solid var(--border-control); border-radius: var(--radius-control);
  padding: 8px 11px; font-family: var(--font-mono); font-size: 13px; transition: border-color 150ms ease;
}
textarea { resize: vertical; }
input:hover, select:hover, textarea:hover { border-color: var(--border-control-hover); }
input:focus-visible, select:focus-visible, textarea:focus-visible, button:focus-visible {
  outline: 2px solid var(--focus-ring); outline-offset: 2px;
}
.path-input-wrap {
  display: flex; align-items: stretch; width: 100%;
  background: var(--canvas-control); border: 1px solid var(--border-control);
  border-radius: var(--radius-control); overflow: hidden;
}
.path-input-wrap:hover { border-color: var(--border-control-hover); }
.path-input-wrap:focus-within { outline: 2px solid var(--focus-ring); outline-offset: 2px; }
.path-input-wrap input[type="text"] { border: none; border-radius: 0; background: transparent; flex: 1; min-width: 0; outline: none; }
.path-browse-btn {
  appearance: none; display: inline-flex; align-items: center; gap: 6px;
  border: none; border-left: 1px solid var(--border-default);
  background: var(--canvas-subtle); color: var(--fg-default);
  font-family: var(--font-sans); font-size: 12.5px; font-weight: 600;
  padding: 0 13px; cursor: pointer; white-space: nowrap; transition: background 150ms ease, color 150ms ease;
}
.path-browse-btn:hover:not(:disabled) { background: var(--accent-subtle); color: var(--accent-fg); }
.path-browse-btn:disabled { opacity: 0.55; cursor: wait; }
.dir-list { max-height: 300px; overflow: auto; border: 1px solid var(--border-default); background: var(--canvas-default); border-radius: var(--radius-control); margin-top: 10px; }
.dir-item { display: flex; justify-content: space-between; align-items: center; padding: 8px 12px; border-bottom: 1px solid var(--border-muted); cursor: pointer; font-family: var(--font-mono); font-size: 12.5px; }
.dir-item:hover { background: var(--canvas-hover); }
.check-row { display: flex; align-items: center; gap: 8px; margin: 7px 0; font-size: 13.5px; cursor: pointer; }
.check-row input[type="checkbox"] { accent-color: var(--accent-emphasis); width: 15px; height: 15px; }
.btn-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.btn {
  appearance: none; display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  border: 1px solid var(--border-control); background: var(--canvas-control);
  color: var(--fg-default); font-family: var(--font-sans); font-size: 13px; font-weight: 600;
  min-height: 36px; padding: 6px 14px; border-radius: var(--radius-control); cursor: pointer;
  transition: background 150ms ease, border-color 150ms ease, color 150ms ease;
}
.btn:hover:not(:disabled) { background: var(--canvas-hover); border-color: var(--border-control-hover); }
.btn:disabled { background: var(--canvas-inset); color: var(--fg-subtle); border-color: var(--border-muted); cursor: not-allowed; }
.btn-primary { background: var(--accent-emphasis); border-color: var(--accent-emphasis); color: var(--fg-on-emphasis); }
.btn-primary:hover:not(:disabled) { background: var(--accent-emphasis-hover); border-color: var(--accent-emphasis-hover); color: var(--fg-on-emphasis); }
.btn-danger:hover:not(:disabled) { border-color: var(--danger-emphasis); color: var(--danger-emphasis); background: var(--danger-subtle); }
.icon-btn { width: 36px; height: 36px; padding: 0; }
.kv-row { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 8px 0; border-bottom: 1px solid var(--border-default); }
.kv-row:last-child { border-bottom: none; }
.progress-track { width: 100%; height: 10px; background: var(--canvas-inset); border-radius: var(--radius-pill); overflow: hidden; margin: 10px 0 14px; border: 1px solid var(--border-default); }
.progress-bar { height: 100%; background: var(--accent-emphasis); transition: width 250ms ease; }
.toast {
  position: fixed; bottom: 20px; right: 24px; z-index: 50; max-width: 460px;
  background: var(--canvas-overlay); color: var(--fg-default); border: 1px solid var(--accent-emphasis);
  padding: 12px 16px; border-radius: var(--radius-control); box-shadow: var(--shadow-overlay);
  display: none; font-size: 13px; font-weight: 500;
}
.toast.visible { display: block; }
dialog {
  background: var(--canvas-overlay); color: var(--fg-default);
  border: 1px solid var(--border-default); border-radius: var(--radius-surface);
  width: min(780px, 92vw); padding: 22px; box-shadow: var(--shadow-overlay);
}
dialog::backdrop { background: var(--canvas-backdrop); }
.diff-box {
  background: var(--canvas-default); border: 1px solid var(--border-default); border-radius: var(--radius-control);
  padding: 12px; font-family: var(--font-mono); font-size: 12.5px; max-height: 360px; overflow: auto; white-space: pre-wrap;
}
.diff-add { color: var(--success-emphasis); }
.diff-del { color: var(--danger-emphasis); }
.kpi-strip { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; margin-bottom: 18px; }
@media (max-width: 780px) { .kpi-strip { grid-template-columns: 1fr; } }
.kpi-box { background: var(--canvas-subtle); border: 1px solid var(--border-default); border-radius: var(--radius-surface); padding: 14px 18px; }
.kpi-val { font-family: var(--font-mono); font-size: 21px; font-weight: 600; color: var(--fg-default); letter-spacing: -0.02em; }
.kpi-lbl { font-size: 12px; color: var(--fg-muted); margin-top: 3px; }
.switch { position: relative; display: inline-block; width: 44px; height: 24px; flex-shrink: 0; }
.switch input { opacity: 0; width: 0; height: 0; }
.slider {
  position: absolute; cursor: pointer; inset: 0; background: var(--border-default);
  border-radius: var(--radius-pill); transition: background 150ms ease;
}
.slider::before {
  content: ""; position: absolute; height: 18px; width: 18px; left: 3px; bottom: 3px;
  background: #ffffff; border-radius: 50%; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.22);
  transition: transform 150ms cubic-bezier(0.16, 1, 0.3, 1);
}
.switch input:checked + .slider { background: var(--accent-emphasis); }
.switch input:checked + .slider::before { transform: translateX(20px); }
.switch input:focus-visible + .slider { outline: 2px solid var(--focus-ring); outline-offset: 2px; }
.skill-list { display: flex; flex-direction: column; gap: 10px; }
.skill-item {
  background: var(--canvas-default); border: 1px solid var(--border-default);
  border-radius: var(--radius-surface); padding: 14px 18px;
  transition: border-color 150ms ease, opacity 150ms ease;
}
.skill-item:hover { border-color: var(--border-control-hover); }
.skill-item.off { opacity: 0.68; background: var(--canvas-subtle); }
.skill-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.skill-meta { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.skill-name { font-family: var(--font-mono); font-size: 14px; font-weight: 600; color: var(--fg-default); }
.skill-desc { margin-top: 7px; padding-left: 54px; color: var(--fg-muted); font-size: 13.5px; line-height: 1.55; max-width: 960px; }
@media (max-width: 640px) { .skill-desc { padding-left: 0; } }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition: none !important; } }
"""
