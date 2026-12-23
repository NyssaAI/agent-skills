"""Responsibility: Build fast local cross-host plugin and standalone skill machine inventory with provenance and drift checks.
Public interface:
+-- build_machine_inventory()
`-- render_machine_inventory_markdown(inventory)
"""

from __future__ import annotations

from pathlib import Path
import re

from package_manager.hook_toggles import build_hooks_viewmodel
from package_manager.host_inventory import (
    has_plugin_manifest,
    read_apm_agent_preferences,
    read_manifest_name_version,
    resolve_installed_host_plugin_dir,
)
from package_manager.machine_inventory_render import (
    count_broken_symlinks,
    extract_skill_version,
    format_plugin_contents,
    is_dev_repo_ahead,
    load_marketplace_map,
    parse_apm_lock,
    read_json_dict,
    render_machine_inventory_markdown as render_machine_inventory_markdown,
)
from package_manager.resolver import list_packages
from package_manager.skill_toggles import build_skills_viewmodel

_DEFAULT_AGENTS: tuple[tuple[str, str, str], ...] = (
    ("claude", "claude-code", "apm-managed"),
    ("gemini-antigravity", "antigravity", "apm-managed"),
    ("codex", "codex", "apm-managed"),
    ("copilot", "copilot", "apm-managed"),
    ("hermes", "hermes", "read-only-inventory"),
)
_AGENT_TO_HOST: dict[str, str] = {
    "claude": "claude-code",
    "gemini-antigravity": "antigravity",
    "codex": "codex",
    "copilot": "copilot",
    "hermes": "hermes",
    "cursor": "cursor",
}


def _configured_agents(home: Path, repo_root: Path | None) -> list[tuple[str, str, str]]:
    prefs = read_apm_agent_preferences(home, repo_root=repo_root)
    raw_agents = prefs.get("agents")
    if not isinstance(raw_agents, dict) or not raw_agents:
        return list(_DEFAULT_AGENTS)
    rows: list[tuple[str, str, str]] = []
    for agent_name, entry in raw_agents.items():
        if not isinstance(entry, dict):
            continue
        treatment = str(entry.get("treatment") or "read-only-inventory")
        if treatment == "ignore":
            continue
        rows.append((str(agent_name), _AGENT_TO_HOST.get(str(agent_name), str(agent_name)), treatment))
    return rows or list(_DEFAULT_AGENTS)


def build_machine_inventory(
    *,
    user_home: Path,
    repo_root: Path | None = None,
    target_workspace: Path | None = None,
    dev_repos_root: Path = Path("/srv/repos/NyssaAI"),
) -> dict[str, object]:
    """Build complete local plugin and standalone skill inventory in under 300ms."""
    home = user_home.resolve()
    apm_ver, lock_map = parse_apm_lock(home / ".apm" / "apm.lock.yaml")
    mkts, mkt_map = load_marketplace_map(home)
    agents = _configured_agents(home, repo_root)
    legacy_pkgs = list_packages(user_home=home, target_workspace=target_workspace)

    plugin_names: set[str] = {name for name, entry in lock_map.items() if entry.get("package_type") != "claude_skill"}
    for row in legacy_pkgs:
        pname = str(row.get("name") or "")
        if pname and (not (home / ".hermes" / "plugins" / pname).is_dir() or any(resolve_installed_host_plugin_dir(home, h, pname) is not None for _, h, _ in agents if h != "hermes")):
            plugin_names.add(pname)

    shared_rows: list[dict[str, object]] = []
    drift_count = 0
    ahead_count = 0
    for pname in sorted(plugin_names):
        host_vers: dict[str, str] = {}
        best_dir: Path | None = None
        best_ver = ""
        for agent_name, host_slug, _ in agents:
            p_dir = resolve_installed_host_plugin_dir(home, host_slug, pname)
            if p_dir is not None:
                parsed = read_manifest_name_version(p_dir)
                ver = parsed[1] if parsed else "0.0.0"
                host_vers[agent_name] = ver
                if not best_ver:
                    best_ver, best_dir = ver, p_dir
            else:
                host_vers[agent_name] = "-"
        if not best_ver:
            continue
        is_ahead = is_dev_repo_ahead(dev_repos_root, pname, best_ver)
        ahead_count += int(is_ahead)
        managed_vals = {host_vers[a] for a, _, t in agents if t == "apm-managed"}
        if len(managed_vals) > 1 or "-" in managed_vals:
            drift_count += 1
        shared_rows.append(
            {
                "name": pname,
                "mkt": mkt_map.get(pname, "! git-url"),
                "lock": f"{best_ver}+dev" if is_ahead else best_ver,
                "hosts": host_vers,
                "contents": format_plugin_contents(best_dir),
                "ahead": is_ahead,
            }
        )

    standalone_rows: list[dict[str, object]] = []
    provenance_count = 0
    slock_doc = read_json_dict(home / ".agents" / ".skill-lock.json")
    slock_skills = slock_doc.get("skills") if isinstance(slock_doc.get("skills"), dict) else {}
    agents_skills_dir = home / ".agents" / "skills"
    if agents_skills_dir.is_dir():
        for s_dir in sorted(agents_skills_dir.iterdir()):
            if not s_dir.is_dir() or s_dir.name.startswith("."):
                continue
            slug = s_dir.name
            l_entry = lock_map.get(slug, {})
            sl_raw = slock_skills.get(slug) if isinstance(slock_skills, dict) else None
            sl_entry: dict[str, object] = {str(k): v for k, v in sl_raw.items()} if isinstance(sl_raw, dict) else {}
            ver = extract_skill_version(s_dir, l_entry, sl_entry)
            in_apm = slug in lock_map
            if in_apm and l_entry.get("source") == "local":
                mkt_tag, provenance_count = "! local", provenance_count + 1
            elif in_apm and slug in mkt_map:
                mkt_tag = mkt_map[slug]
            elif in_apm and sl_entry:
                mkt_tag = "skills.sh"
            elif in_apm:
                mkt_tag, provenance_count = "! git-url", provenance_count + 1
            elif sl_entry:
                mkt_tag, provenance_count = "! npx", provenance_count + 1
            else:
                mkt_tag, provenance_count = "! local", provenance_count + 1
            lock_cell = f"!{ver.lstrip('@')}" if mkt_tag == "! npx" else ver
            has_hook = (s_dir / "SKILL.md").is_file() and "\nhooks:\n" in (s_dir / "SKILL.md").read_text(encoding="utf-8", errors="ignore")
            host_cells: dict[str, str] = {}
            for agent_name, host_slug, treatment in agents:
                if host_slug in {"antigravity", "codex", "copilot"}:
                    host_cells[agent_name] = ver
                elif host_slug == "claude-code":
                    if (home / ".claude" / "skills" / slug).exists():
                        host_cells[agent_name] = ver
                    else:
                        host_cells[agent_name] = "DRIFT(-)" if treatment == "apm-managed" else "-"
                        drift_count += int(treatment == "apm-managed")
                elif host_slug == "hermes":
                    host_cells[agent_name] = ver if (home / ".hermes" / "skills" / slug).exists() else "-"
                else:
                    host_cells[agent_name] = "-"
            standalone_rows.append({"name": slug, "mkt": mkt_tag, "lock": lock_cell, "hosts": host_cells, "contents": "1sk 1hk" if has_hook else "1sk"})

    hermes_plugins = home / ".hermes" / "plugins"
    if hermes_plugins.is_dir():
        for hp in sorted(hermes_plugins.iterdir()):
            if not hp.is_dir() or hp.name.startswith(".") or hp.name in plugin_names or not has_plugin_manifest(hp):
                continue
            parsed = read_manifest_name_version(hp)
            ver = parsed[1] if parsed else "0.0.0"
            mkt_tag = "hermes-hub" if read_json_dict(hp / ".hermes-catalog.json") else "! local"
            provenance_count += int(mkt_tag.startswith("!"))
            standalone_rows.append({"name": hp.name, "mkt": mkt_tag, "lock": "-", "hosts": {a: (ver if h == "hermes" else "-") for a, h, _ in agents}, "contents": "1plg"})

    curated_dir = home / ".codex" / "plugins" / "cache" / "openai-curated-remote"
    if curated_dir.is_dir():
        cur_pkgs = [p.name for p in sorted(curated_dir.iterdir()) if p.is_dir() and not p.name.startswith(".")]
        if cur_pkgs:
            toml_txt = (home / ".codex" / "config.toml").read_text(encoding="utf-8", errors="ignore") if (home / ".codex" / "config.toml").is_file() else ""
            off_cnt = sum(1 for p in cur_pkgs if re.search(rf'\[plugins\."{re.escape(p)}@openai-curated-remote"\]\s*enabled\s*=\s*false', toml_txt))
            standalone_rows.append({"name": "openai-curated-remote", "mkt": "openai-curated", "lock": "-", "hosts": {a: (f"{len(cur_pkgs) - off_cnt}on/{off_cnt}off" if h == "codex" else "-") for a, h, _ in agents}, "contents": f"{len(cur_pkgs)}plg"})

    sk_vm = build_skills_viewmodel(user_home=home, repo_root=repo_root)
    hk_vm = build_hooks_viewmodel(user_home=home, repo_root=repo_root)
    return {
        "apm_version": apm_ver,
        "scope": "Project" if target_workspace is not None else "Global",
        "marketplaces": mkts,
        "skills_enabled": int(str(sk_vm.get("enabled_count", 0))),
        "hooks_active": int(str(hk_vm.get("active_hooks", 0))),
        "hooks_total": int(str(hk_vm.get("total_hooks", 0))),
        "agents": [{"name": a, "host": h, "treatment": t} for a, h, t in agents],
        "shared_plugins": shared_rows,
        "standalone_items": standalone_rows,
        "alerts": {"provenance": provenance_count, "drift": drift_count, "broken_links": count_broken_symlinks(home), "dev_ahead": ahead_count},
        "packages": legacy_pkgs,
    }
