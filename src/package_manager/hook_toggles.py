"""Responsibility: Read and persist layered per-plugin and per-hook toggles and build the top-level Hooks configurator view-model.
Public interface:
+-- build_hooks_viewmodel()
+-- read_hook_config(user_home, repo_root)
`-- set_hook_toggle()
"""

from __future__ import annotations

from collections.abc import Sequence
import json
from pathlib import Path

from package_manager.hook_discovery import (
    HOOK_TARGET_HOSTS,
    detect_official_telemetry_hosts,
    discover_plugin_hooks,
)


def read_hook_config(user_home: Path, repo_root: Path | None = None) -> dict[str, object]:
    """Read layered hooks.plugins, hooks.items, and telemetry.enabled from Global and Project config.json."""
    roots = [user_home.resolve()]
    if repo_root is not None and repo_root.resolve() != user_home.resolve():
        roots.append(repo_root.resolve())
    plugins_cfg: dict[str, dict[str, object]] = {}
    items_cfg: dict[str, dict[str, object]] = {}
    telemetry_on = False
    for root in roots:
        cfg_file = root / ".nyssa-ai" / "agent-skills" / "config.json"
        if not cfg_file.is_file():
            continue
        try:
            loaded: object = json.loads(cfg_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(loaded, dict):
            continue
        raw_tel = loaded.get("telemetry")
        if isinstance(raw_tel, dict) and isinstance(raw_tel.get("enabled"), bool):
            telemetry_on = bool(raw_tel["enabled"])
        hooks_sec = loaded.get("hooks")
        if not isinstance(hooks_sec, dict):
            continue
        raw_p = hooks_sec.get("plugins")
        if isinstance(raw_p, dict):
            for pk, pv in raw_p.items():
                if isinstance(pv, dict):
                    plugins_cfg[str(pk)] = {**plugins_cfg.get(str(pk), {}), **{str(k): v for k, v in pv.items()}}
                elif isinstance(pv, bool):
                    plugins_cfg[str(pk)] = {"enabled": pv}
        raw_i = hooks_sec.get("items")
        if isinstance(raw_i, dict):
            for ik, iv in raw_i.items():
                if isinstance(iv, dict):
                    items_cfg[str(ik)] = {**items_cfg.get(str(ik), {}), **{str(k): v for k, v in iv.items()}}
    return {"plugins": plugins_cfg, "items": items_cfg, "telemetry_enabled": telemetry_on}


def build_hooks_viewmodel(*, user_home: Path, repo_root: Path | None = None) -> dict[str, object]:
    """Build the top-level Hooks tab view-model grouped per plugin with conflict and host state."""
    home = user_home.resolve()
    cfg = read_hook_config(home, repo_root=repo_root)
    raw_plugins_cfg = cfg.get("plugins")
    plugins_cfg: dict[str, object] = {str(k): v for k, v in raw_plugins_cfg.items()} if isinstance(raw_plugins_cfg, dict) else {}
    raw_items_cfg = cfg.get("items")
    items_cfg: dict[str, object] = {str(k): v for k, v in raw_items_cfg.items()} if isinstance(raw_items_cfg, dict) else {}
    tel_enabled = bool(cfg.get("telemetry_enabled"))
    conflicts = detect_official_telemetry_hosts(home)
    plugin_meta, descriptors = discover_plugin_hooks(home, repo_root=repo_root)

    grouped: dict[str, list[dict[str, object]]] = {p: [] for p in plugin_meta}
    total_hooks = 0
    active_hooks = 0

    for desc in descriptors:
        total_hooks += 1
        _, default_hosts = plugin_meta[desc.plugin]
        raw_p_entry = plugins_cfg.get(desc.plugin)
        plugin_on = bool(raw_p_entry.get("enabled", True)) if isinstance(raw_p_entry, dict) else True

        raw_i_entry = items_cfg.get(desc.hook_id)
        i_entry: dict[str, object] = {str(k): v for k, v in raw_i_entry.items()} if isinstance(raw_i_entry, dict) else {}
        default_item_on = tel_enabled if desc.is_telemetry else True
        item_on = bool(i_entry["enabled"]) if isinstance(i_entry.get("enabled"), bool) else default_item_on

        raw_ihosts = i_entry.get("hosts")
        if isinstance(raw_ihosts, list):
            configured_hosts = [str(h) for h in raw_ihosts if str(h) in HOOK_TARGET_HOSTS]
        else:
            configured_hosts = [h for h in default_hosts if not (desc.is_telemetry and h in conflicts)]

        effective_on = plugin_on and item_on and len(configured_hosts) > 0
        if effective_on:
            active_hooks += 1
        hook_conflicts = {h: reason for h, reason in conflicts.items() if desc.is_telemetry}
        grouped.setdefault(desc.plugin, []).append(
            {
                "hook_id": desc.hook_id,
                "plugin": desc.plugin,
                "slug": desc.slug,
                "events": list(desc.events),
                "matcher": desc.matcher,
                "timeout": desc.timeout,
                "summary": desc.summary,
                "is_telemetry": desc.is_telemetry,
                "enabled": item_on,
                "effective_enabled": effective_on,
                "hosts": configured_hosts,
                "available_hosts": list(HOOK_TARGET_HOSTS),
                "official_conflicts": hook_conflicts,
            }
        )

    plugin_cards: list[dict[str, object]] = []
    for pkg_name, (ver, def_hosts) in plugin_meta.items():
        raw_pe = plugins_cfg.get(pkg_name)
        p_on = bool(raw_pe.get("enabled", True)) if isinstance(raw_pe, dict) else True
        p_hooks = grouped.get(pkg_name, [])
        if not p_hooks:
            continue
        plugin_cards.append(
            {
                "plugin": pkg_name,
                "version": ver,
                "enabled": p_on,
                "installed_hosts": list(def_hosts),
                "active_hook_count": sum(1 for h in p_hooks if h.get("effective_enabled")),
                "total_hook_count": len(p_hooks),
                "hooks": p_hooks,
            }
        )

    return {
        "plugin_count": len(plugin_cards),
        "total_hooks": total_hooks,
        "active_hooks": active_hooks,
        "supported_hosts": list(HOOK_TARGET_HOSTS),
        "official_telemetry_conflicts": conflicts,
        "config_path": str(home / ".nyssa-ai" / "agent-skills" / "config.json"),
        "plugins": plugin_cards,
    }


def set_hook_toggle(
    *,
    user_home: Path,
    repo_root: Path | None = None,
    plugin: str | None = None,
    hook_id: str | None = None,
    enabled: bool | None = None,
    hosts: Sequence[str] | None = None,
    scope: str = "global",
) -> dict[str, object]:
    """Persist a per-plugin master toggle or per-hook toggle/host list into Global or Project config.json."""
    if not plugin and not hook_id:
        return {"passed": False, "error": "Provide either 'plugin' or 'hook_id' to update hook toggles."}
    target_root = repo_root.resolve() if (scope == "project" and repo_root is not None) else user_home.resolve()
    if (target_root / "0-inbox").is_dir() and (target_root / "4-archives").is_dir():
        return {"passed": False, "error": "Refusing to write .nyssa-ai/ hook config inside vault_root."}

    cfg_path = target_root / ".nyssa-ai" / "agent-skills" / "config.json"
    doc: dict[str, object] = {}
    if cfg_path.is_file():
        try:
            loaded: object = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                doc = {str(k): v for k, v in loaded.items()}
        except (OSError, json.JSONDecodeError):
            doc = {}

    raw_hdoc = doc.get("hooks")
    hooks_sec: dict[str, object] = {str(k): v for k, v in raw_hdoc.items()} if isinstance(raw_hdoc, dict) else {}
    if plugin:
        raw_psec = hooks_sec.get("plugins")
        p_map: dict[str, object] = {str(k): v for k, v in raw_psec.items()} if isinstance(raw_psec, dict) else {}
        cur_p = p_map.get(plugin)
        merged_p = {str(k): v for k, v in cur_p.items()} if isinstance(cur_p, dict) else {}
        if enabled is not None:
            merged_p["enabled"] = bool(enabled)
        p_map[plugin] = merged_p
        hooks_sec["plugins"] = p_map

    if hook_id:
        raw_isec = hooks_sec.get("items")
        i_map: dict[str, object] = {str(k): v for k, v in raw_isec.items()} if isinstance(raw_isec, dict) else {}
        cur_i = i_map.get(hook_id)
        merged_i = {str(k): v for k, v in cur_i.items()} if isinstance(cur_i, dict) else {}
        if enabled is not None:
            merged_i["enabled"] = bool(enabled)
        if hosts is not None:
            merged_i["hosts"] = [h for h in hosts if h in HOOK_TARGET_HOSTS]
        i_map[hook_id] = merged_i
        hooks_sec["items"] = i_map

    doc["hooks"] = hooks_sec
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return {"passed": True, "scope": scope, "config_path": str(cfg_path), "plugin": plugin, "hook_id": hook_id, "enabled": enabled}
