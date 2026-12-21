"""Responsibility: Platform-aware Chat UI / Web UI selector, unified 4-section Chat UI snapshot builder, and Markdown renderer.
Public interface:
+-- build_chat_ui_snapshot()
+-- read_plugin_version(repo_root)
+-- render_chat_ui_markdown(snapshot)
`-- resolve_config_ui_preference()
"""

from __future__ import annotations

from collections.abc import Mapping
import json
import os
from pathlib import Path
import sys

from package_manager.hook_toggles import build_hooks_viewmodel
from package_manager.skill_toggles import build_skills_viewmodel
from setup_doctor.doctor_dashboard import PLUGIN_BUNDLE_ROOT, build_doctor_viewmodel


def read_plugin_version(repo_root: Path | None = None) -> str:
    """Read the canonical SemVer string from plugin.json across repo_root or PLUGIN_BUNDLE_ROOT."""
    for root in (repo_root, PLUGIN_BUNDLE_ROOT):
        if root is not None and (root / "plugin.json").is_file():
            try:
                doc: object = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
                if isinstance(doc, dict) and isinstance(doc.get("version"), str) and doc["version"].strip():
                    return str(doc["version"]).strip()
            except (OSError, json.JSONDecodeError):
                continue
    return "0.0.0"


def resolve_config_ui_preference(
    *,
    platform_name: str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Default to Chat UI on Linux (while offering Web UI) and offer both Web UI and Chat UI on desktop OSes."""
    plat = (platform_name if platform_name is not None else sys.platform).strip().lower()
    active_env = env if env is not None else os.environ
    is_linux = plat.startswith("linux")
    has_display = bool(active_env.get("DISPLAY") or active_env.get("WAYLAND_DISPLAY")) if is_linux else True
    return {
        "platform": plat,
        "is_linux": is_linux,
        "default_ui": "chat" if is_linux else "web",
        "offer_web_ui": True,
        "offer_chat_ui": True,
        "has_gui_display": has_display,
        "guidance": (
            "Linux detected: defaulting to interactive Chat UI; Local Web Console remains available via `apm.py web` (--web)."
            if is_linux
            else "Desktop OS detected: both Local Web Console (`apm.py web`) and interactive Chat UI (`apm.py chat`) are available."
        ),
    }


def build_chat_ui_snapshot(
    *,
    user_home: Path,
    repo_root: Path,
    vault_root: Path | None = None,
    runtime_root: Path | None = None,
    platform_name: str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Build the unified 4-section Chat UI view-model (Skills, Doctor, Guided Setup, Telemetry)."""
    from setup_doctor.setup_wizard import build_setup_plan
    from telemetry.telemetry_tui import build_telemetry_viewmodel

    resolved_home = user_home.resolve()
    resolved_repo = repo_root.resolve()
    return {
        "ui_mode": resolve_config_ui_preference(platform_name=platform_name, env=env),
        "skills": build_skills_viewmodel(user_home=resolved_home, repo_root=resolved_repo),
        "hooks": build_hooks_viewmodel(user_home=resolved_home, repo_root=resolved_repo),
        "doctor": build_doctor_viewmodel(repo_root=resolved_repo, user_home=resolved_home, vault_root=vault_root),
        "setup": build_setup_plan(user_home=resolved_home, repo_root=resolved_repo, vault_root=vault_root),
        "telemetry": build_telemetry_viewmodel(user_home=resolved_home, runtime_root=runtime_root, repo_root=resolved_repo),
    }


def render_chat_ui_markdown(snapshot: Mapping[str, object]) -> str:
    """Format the 4-section interactive Chat UI dashboard with Linux Web UI fallback offer."""
    ui = snapshot.get("ui_mode") if isinstance(snapshot.get("ui_mode"), Mapping) else {}
    sk = snapshot.get("skills") if isinstance(snapshot.get("skills"), Mapping) else {}
    hk = snapshot.get("hooks") if isinstance(snapshot.get("hooks"), Mapping) else {}
    doc = snapshot.get("doctor") if isinstance(snapshot.get("doctor"), Mapping) else {}
    tel = snapshot.get("telemetry") if isinstance(snapshot.get("telemetry"), Mapping) else {}
    assert isinstance(ui, Mapping) and isinstance(sk, Mapping) and isinstance(hk, Mapping) and isinstance(doc, Mapping) and isinstance(tel, Mapping)

    is_linux = bool(ui.get("is_linux"))
    banner = (
        "> **Chat UI (Linux Default)**: Linux detected, so interactive Chat UI is active by default. "
        "Prefer the browser? Reply **open web UI** (or run `apm.py web` / `--web`) to launch the Local Web Console on `127.0.0.1`."
        if is_linux
        else "> **Chat UI Configurator**: Configure below in chat, or reply **open web UI** (`apm.py web` / `--web`) to use the Local Web Console."
    )
    ver = str(doc.get("version") or read_plugin_version())
    lines = [
        f"## Nyssa AI Agent Skills Configurator (v{ver}) [{doc.get('overall_status', 'OK')}]",
        banner,
        "",
        f"### 1. Skills ({sk.get('enabled_count', 0)}/{sk.get('total_count', 0)} enabled, ~{sk.get('active_tokens', 0)} active tok, ~{sk.get('saved_tokens', 0)} saved)",
        "",
        "| # | Status | Skill | Package | Tokens | Summary |",
        "| :---: | :---: | :--- | :--- | :---: | :--- |",
    ]
    raw_skills = sk.get("skills")
    if isinstance(raw_skills, list):
        for idx, item in enumerate(raw_skills, start=1):
            if isinstance(item, Mapping):
                st = "ON" if item.get("enabled") else "OFF"
                lines.append(
                    f"| `{idx}` | `{st}` | `{item.get('name')}` | `{item.get('package')} v{item.get('version')}` | `~{item.get('estimated_tokens')}` | {item.get('summary')} |"
                )

    lines.extend([
        "",
        f"### 2. Hooks ({hk.get('active_hooks', 0)}/{hk.get('total_hooks', 0)} active across {hk.get('plugin_count', 0)} plugin(s))",
        "",
        "| Status | Plugin | Hook | Events | Hosts |",
        "| :---: | :--- | :--- | :--- | :--- |",
    ])
    raw_hplugins = hk.get("plugins")
    if isinstance(raw_hplugins, list):
        for p_card in raw_hplugins:
            if isinstance(p_card, Mapping):
                raw_hrows = p_card.get("hooks")
                for h_row in (raw_hrows if isinstance(raw_hrows, list) else []):
                    if isinstance(h_row, Mapping):
                        hst = "ON" if h_row.get("effective_enabled") else "OFF"
                        raw_evs = h_row.get("events")
                        evs = ", ".join(str(e) for e in raw_evs) if isinstance(raw_evs, list) else ""
                        raw_ht = h_row.get("hosts")
                        h_targets = ", ".join(str(t) for t in raw_ht) if isinstance(raw_ht, list) and raw_ht else "none"
                        lines.append(
                            f"| `{hst}` | `{p_card.get('plugin')} v{p_card.get('version')}` | `{h_row.get('hook_id')}` | `{evs}` | `{h_targets}` |"
                        )

    scopes = doc.get("scopes") if isinstance(doc.get("scopes"), Mapping) else {}
    v_info = doc.get("vault") if isinstance(doc.get("vault"), Mapping) else {}
    vc_info = doc.get("voice") if isinstance(doc.get("voice"), Mapping) else {}
    assert isinstance(scopes, Mapping) and isinstance(v_info, Mapping) and isinstance(vc_info, Mapping)
    g_sc = scopes.get("global") if isinstance(scopes.get("global"), Mapping) else {}
    p_sc = scopes.get("project") if isinstance(scopes.get("project"), Mapping) else {}
    assert isinstance(g_sc, Mapping) and isinstance(p_sc, Mapping)

    v_detail = f"preset=`{v_info.get('preset', 'standard')}`"
    if int(v_info.get("case_warning_count", 0) or 0) > 0:
        v_detail += f", {v_info.get('case_warning_count')} case warning(s) (`fix-case --apply`)"
    lines.extend([
        "",
        "### 3. Home & Doctor + 4. Guided Setup",
        "",
        "| Scope / Feature | Path / Profile | Status | Detail |",
        "| :--- | :--- | :---: | :--- |",
        f"| **Global Scope** | `{g_sc.get('path', '~/.nyssa-ai')}` | `{g_sc.get('status', 'OK')}` | Base config + `runtime/` |",
        f"| **Project Scope** | `{p_sc.get('path', '(auto)')}` | `{p_sc.get('status', 'OK')}` | Optional repo overrides |",
        f"| **Vault Scope (`vault_root`)** | `{v_info.get('path', '(unset)')}` | `{'OK' if v_info.get('passed') else 'WARN'}` | {v_detail} |",
        f"| **Writing Voice** | `{'Shipped Baseline' if vc_info.get('is_default_fallback') else vc_info.get('scope', 'global')}` | `OK` | Atomic voice bundle |",
    ])
    raw_hosts = doc.get("hosts")
    if isinstance(raw_hosts, list):
        installed_hosts = [h for h in raw_hosts if isinstance(h, Mapping) and h.get("installed")]
        if installed_hosts:
            lines.extend(["", "| Installed Host | Version | Status |", "| :--- | :--- | :---: |"])
            for h in installed_hosts:
                lines.append(
                    f"| `{h.get('host')}` | `{h.get('installed_version') or '-'}` | `{'OK' if h.get('healthy') else 'DRIFT'}` |"
                )

    lines.extend(["", f"### 5. Telemetry & Stores (Opt-In: `{'ENABLED' if tel.get('opt_in_enabled') else 'DISABLED'}`)"])
    rules_vm = tel.get("capture_rules") if isinstance(tel.get("capture_rules"), Mapping) else {}
    assert isinstance(rules_vm, Mapping)
    watched_p = rules_vm.get("watch_plugins")
    watched_label = ", ".join(f"`{p}`" for p in watched_p) if isinstance(watched_p, list) and watched_p else "`all installed plugins`"
    excl_p = rules_vm.get("exclude_paths")
    excl_part = f", excluding `{len(excl_p)}` path(s)" if isinstance(excl_p, list) and excl_p else ""
    det_label = str(rules_vm.get("capture_detail") or "debug")
    lines.append(f"- **Capture Rules**: when `{rules_vm.get('when', 'all-turns')}` (`{det_label}` detail), watching {watched_label}{excl_part}")
    raw_sinks = tel.get("sinks")
    if isinstance(raw_sinks, list) and raw_sinks:
        lines.extend(["", "| Telemetry Sink | Auth Status | Endpoint |", "| :--- | :--- | :--- |"])
        for s in raw_sinks:
            if isinstance(s, Mapping):
                u_str = str(s.get("url") or "-")
                lines.append(f"| **{s.get('name')}** | `{s.get('masked_auth')}` | `{u_str}` |")
    lf_mcp = tel.get("langfuse_mcp") if isinstance(tel.get("langfuse_mcp"), Mapping) else {}
    if isinstance(lf_mcp, Mapping) and lf_mcp:
        ts_label = f", toolsets=`{lf_mcp.get('toolsets')}`" if lf_mcp.get("toolsets") else ""
        lines.append(
            f"- **Sealed Langfuse MCP Broker**: `{'ON' if lf_mcp.get('enabled', True) else 'OFF'}` "
            f"(Docs MCP: `{'ON' if lf_mcp.get('docs_enabled', True) else 'OFF'}`{ts_label})"
        )
    comp = tel.get("companion_skills") if isinstance(tel.get("companion_skills"), Mapping) else {}
    lf_comp = comp.get("langfuse") if isinstance(comp, Mapping) and isinstance(comp.get("langfuse"), Mapping) else {}
    if isinstance(lf_comp, Mapping) and lf_comp:
        dup_warn = " [WARN: duplicate APM copy; run `otel_traces.py dedupe-skills`]" if lf_comp.get("has_duplicates") else ""
        ch_str = ", ".join(str(c) for c in lf_comp.get("active_channels", [])) or "not installed"
        lines.append(f"- **Official Langfuse Skills (`langfuse` + `migrate-to-langfuse`)**: `{ch_str}`{dup_warn}")
    bf = tel.get("backfill") if isinstance(tel.get("backfill"), Mapping) else {}
    assert isinstance(bf, Mapping)
    match_note = f" (`{bf.get('matching_pending', 0)}` matching Capture Rules)" if bf.get("rules_filter_active") else ""
    lines.extend([
        f"- **Historical Transcripts**: `{bf.get('total_pending', 0)}` pending{match_note} / `{bf.get('total_watermarked', 0)}` exported",
        "",
        "### Quick Actions (Reply in Chat or Run CLI)",
        "1. **Toggle a skill**: *\"Turn off `manage-vault`\"* (`apm.py skills disable <skill> --json`)",
        "2. **Toggle plugin hooks**: *\"Disable `product-factory` hooks on Cursor\"* (`apm.py hooks disable product-factory:safety-guard --json`)",
        "3. **Guided Setup**: *\"Set my vault to `<path>` and sync hosts\"* (`apm.py setup --vault-root <path> --apply --json`)",
        "4. **Doctor repair**: *\"Sync drifted hosts\"* (`apm.py doctor --repair all --json`)",
        "5. **Target specific plugins**: *\"Watch `product-factory` and `plugin-builder`\"* (`otel_traces.py configure-rules --when plugin-used --watch-plugins product-factory plugin-builder --json`)",
        "6. **Telemetry & Langfuse MCP setup**: *\"Configure Langfuse with this `.env` block\"* (`otel_traces.py configure-sink --sink langfuse --from-stdin --json`)",
        "7. **Switch to Web UI**: *\"Open the Web Console\"* (`apm.py web` / `--web`)",
    ])
    return "\n".join(lines)
