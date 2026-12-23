"""Responsibility: Discover all installed plugin packages and standalone ~/.agents/skills entries for skill toggles.
Public interface:
+-- discover_all_installed_packages_for_skills(user_home, repo_root, default_core_ver)
`-- discover_standalone_agent_skills(user_home, toggles, parse_meta_fn)
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from package_manager.host_inventory import (
    discover_external_installed_packages,
    resolve_installed_host_plugin_dir,
)
from package_manager.host_merger import SUPPORTED_APM_HOSTS
from package_manager.lockfile import load_lockfile


def discover_all_installed_packages_for_skills(
    user_home: Path,
    repo_root: Path | None,
    default_core_ver: str,
) -> dict[str, tuple[str, tuple[str, ...]]]:
    """Return package_name -> (version, hosts) across lock.json and external/APM host installs."""
    home = user_home.resolve()
    locks = load_lockfile(home)
    pkg_versions: dict[str, tuple[str, tuple[str, ...]]] = {
        name: (entry.version, entry.hosts) for name, entry in locks.items()
    }
    for ext in discover_external_installed_packages(home):
        pname = str(ext.get("name") or "").strip()
        if not pname or pname in pkg_versions:
            continue
        ver = str(ext.get("version") or "0.0.0")
        raw_hosts = ext.get("hosts")
        hosts = tuple(
            str(h.get("host"))
            for h in (raw_hosts if isinstance(raw_hosts, list) else [])
            if isinstance(h, Mapping) and h.get("host")
        )
        if hosts:
            pkg_versions[pname] = (ver, hosts)
    if "agent-skills" not in pkg_versions:
        active_hosts = tuple(
            h for h in SUPPORTED_APM_HOSTS if resolve_installed_host_plugin_dir(home, h, "agent-skills") is not None
        )
        pkg_versions["agent-skills"] = (
            default_core_ver,
            active_hosts or ("antigravity", "claude-code", "codex", "cursor"),
        )
    return pkg_versions


def discover_standalone_agent_skills(
    user_home: Path,
    toggles: Mapping[str, bool],
    parse_meta_fn: Callable[[Path, Path, str], tuple[str, int]],
    existing_slugs: set[str],
) -> list[dict[str, object]]:
    """Discover standalone skills under ~/.agents/skills/* not already covered by a plugin package."""
    home = user_home.resolve()
    skills_dir = home / ".agents" / "skills"
    if not skills_dir.is_dir():
        return []
    rows: list[dict[str, object]] = []
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        slug = skill_md.parent.name
        if slug in existing_slugs:
            continue
        is_on = toggles.get(slug, True)
        summary, est_tok = parse_meta_fn(skill_md, skill_md.parent, slug)
        hosts = [h for h, marker in (("antigravity", ".gemini"), ("claude-code", ".claude"), ("codex", ".codex"), ("copilot", ".agents")) if (home / marker).is_dir()]
        rows.append(
            {
                "name": slug,
                "package": "standalone",
                "version": "local",
                "enabled": is_on,
                "summary": summary,
                "companion_rules": [],
                "estimated_tokens": est_tok,
                "hosts": hosts or ["antigravity", "codex", "copilot"],
            }
        )
    return rows
