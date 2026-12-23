"""Responsibility: Discover installed host plugins across flat and marketplace-cache layouts, layer APM preferences, and deduplicate shared baseline rules.
Public interface:
+-- deduplicate_shared_baseline_across_dirs(plugin_dirs, preferred_owner)
+-- discover_external_installed_packages(user_home)
+-- has_plugin_manifest(directory)
+-- read_apm_agent_preferences(user_home, repo_root)
+-- read_manifest_name_version(directory)
`-- resolve_installed_host_plugin_dir(scope_root, host, package_name)
"""

from __future__ import annotations

from collections.abc import Sequence
import hashlib
import json
from pathlib import Path
import re

from package_manager.host_merger import SUPPORTED_APM_HOSTS, host_plugin_dir

_MANIFEST_JSON_RELS: tuple[str, ...] = (
    "plugin.json",
    ".claude-plugin/plugin.json",
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
    "gemini-extension.json",
)
_EXCLUDED_MARKETPLACES: frozenset[str] = frozenset({"openai-curated-remote"})


def _read_json_dict(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {str(k): v for k, v in loaded.items()} if isinstance(loaded, dict) else {}


def has_plugin_manifest(directory: Path) -> bool:
    """Return True when directory contains a recognized JSON or Hermes plugin manifest."""
    if not directory.is_dir():
        return False
    return any((directory / rel).is_file() for rel in _MANIFEST_JSON_RELS) or (directory / "plugin.yaml").is_file()


def read_manifest_name_version(directory: Path) -> tuple[str, str] | None:
    """Extract (name, version) from a plugin bundle directory if a recognized manifest exists."""
    for rel in _MANIFEST_JSON_RELS:
        cand = directory / rel
        if not cand.is_file():
            continue
        doc = _read_json_dict(cand)
        raw_name = doc.get("name")
        if isinstance(raw_name, str) and raw_name.strip():
            raw_ver = doc.get("version")
            ver = str(raw_ver).strip() if isinstance(raw_ver, str) and raw_ver.strip() else "0.0.0"
            return raw_name.strip(), ver

    hermes_yaml = directory / "plugin.yaml"
    if hermes_yaml.is_file():
        try:
            raw = hermes_yaml.read_text(encoding="utf-8-sig")
        except OSError:
            return None
        name_m = re.search(r"^name:\s*['\"]?([^'\"#\r\n]+?)['\"]?\s*$", raw, re.M)
        ver_m = re.search(r"^version:\s*['\"]?([^'\"#\r\n]+?)['\"]?\s*$", raw, re.M)
        if name_m:
            return name_m.group(1).strip(), (ver_m.group(1).strip() if ver_m else "0.0.0")
    return None


def _version_sort_key(ver: str) -> tuple[int, ...]:
    nums = [int(tok) for tok in re.findall(r"\d+", ver)]
    return tuple(nums) if nums else (0,)


def _latest_cache_dir(cache_root: Path, package_name: str) -> Path | None:
    if not cache_root.is_dir():
        return None
    candidates: list[tuple[tuple[int, ...], str, Path]] = []
    for mkt in sorted(cache_root.iterdir()):
        if not mkt.is_dir() or mkt.name.startswith(".") or mkt.name in _EXCLUDED_MARKETPLACES:
            continue
        pkg_dir = mkt / package_name
        if not pkg_dir.is_dir():
            continue
        if has_plugin_manifest(pkg_dir):
            parsed = read_manifest_name_version(pkg_dir)
            ver = parsed[1] if parsed else "0.0.0"
            candidates.append((_version_sort_key(ver), pkg_dir.as_posix(), pkg_dir))
        for ver_dir in sorted(pkg_dir.iterdir()):
            if ver_dir.is_dir() and not ver_dir.name.startswith(".") and has_plugin_manifest(ver_dir):
                parsed = read_manifest_name_version(ver_dir)
                ver = parsed[1] if parsed else ver_dir.name
                candidates.append((_version_sort_key(ver), ver_dir.as_posix(), ver_dir))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[-1][2]


def resolve_installed_host_plugin_dir(
    scope_root: Path,
    host: str,
    package_name: str,
    *,
    is_project_scope: bool = False,
) -> Path | None:
    """Resolve the active installed directory for package_name across flat and marketplace-cache host layouts."""
    base = scope_root.resolve()
    flat = host_plugin_dir(base, host, package_name, is_project_scope=is_project_scope)
    if has_plugin_manifest(flat):
        return flat
    if is_project_scope:
        return None

    if host == "claude-code":
        ip_doc = _read_json_dict(base / ".claude" / "plugins" / "installed_plugins.json")
        raw_plugins = ip_doc.get("plugins")
        if isinstance(raw_plugins, dict):
            for key, entries in sorted(raw_plugins.items()):
                if key != package_name and not str(key).startswith(f"{package_name}@"):
                    continue
                if isinstance(entries, list) and entries and isinstance(entries[0], dict):
                    raw_path = entries[0].get("installPath")
                    if isinstance(raw_path, str) and raw_path.strip():
                        cand = Path(raw_path)
                        if has_plugin_manifest(cand):
                            return cand
        local_dir = base / ".claude" / "plugins" / "local" / package_name
        if has_plugin_manifest(local_dir):
            return local_dir
        return _latest_cache_dir(base / ".claude" / "plugins" / "cache", package_name)

    if host == "codex":
        local_dir = base / ".codex" / "plugins" / "local" / package_name
        cache_dir = _latest_cache_dir(base / ".codex" / "plugins" / "cache", package_name)
        if has_plugin_manifest(local_dir) and cache_dir is not None:
            l_ver = (read_manifest_name_version(local_dir) or (package_name, "0.0.0"))[1]
            c_ver = (read_manifest_name_version(cache_dir) or (package_name, "0.0.0"))[1]
            return cache_dir if _version_sort_key(c_ver) > _version_sort_key(l_ver) else local_dir
        if has_plugin_manifest(local_dir):
            return local_dir
        return cache_dir

    return None


def read_apm_agent_preferences(user_home: Path, repo_root: Path | None = None) -> dict[str, object]:
    """Read layered Microsoft APM preferences from .nyssa-ai/agent-skills/config.json with legacy fallback."""
    home = user_home.resolve()
    merged: dict[str, object] = {}
    roots: list[Path] = [home]
    if repo_root is not None and repo_root.resolve() != home:
        roots.append(repo_root.resolve())
    for root in roots:
        doc = _read_json_dict(root / ".nyssa-ai" / "agent-skills" / "config.json")
        apm_block = doc.get("apm")
        if isinstance(apm_block, dict):
            merged.update({str(k): v for k, v in apm_block.items()})
    if not merged:
        legacy = _read_json_dict(home / ".nyssa-ai" / "vps-operations" / "config.json").get("apm")
        if isinstance(legacy, dict):
            merged = {str(k): v for k, v in legacy.items()}
    return merged


def _load_microsoft_apm_lock_meta(user_home: Path) -> dict[str, tuple[str, str]]:
    """Map plugin name -> (repo_url, resolved_commit) from ~/.apm/apm.lock.yaml."""
    lock_path = user_home.resolve() / ".apm" / "apm.lock.yaml"
    if not lock_path.is_file():
        return {}
    meta: dict[str, tuple[str, str]] = {}
    cur_repo = ""
    cur_name = ""
    cur_sha = ""
    for line in lock_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m_repo = re.match(r"^-\s*repo_url:\s*(\S+)\s*$", line)
        if m_repo:
            if cur_name and cur_repo:
                meta[cur_name] = (cur_repo, cur_sha)
            cur_repo = m_repo.group(1).strip().strip("'\"")
            cur_name = cur_repo.rstrip("/").split("/")[-1]
            cur_sha = ""
            continue
        m_name = re.match(r"^  name:\s*(\S+)\s*$", line)
        if m_name:
            cur_name = m_name.group(1).strip().strip("'\"")
            continue
        m_sha = re.match(r"^  resolved_commit:\s*([0-9a-fA-F]{7,40})\s*$", line)
        if m_sha:
            cur_sha = m_sha.group(1).lower()
    if cur_name and cur_repo:
        meta[cur_name] = (cur_repo, cur_sha)
    return meta


def _discover_candidate_names(user_home: Path) -> list[str]:
    names: set[str] = set()
    home = user_home.resolve()
    for rel in (".gemini/config/plugins", ".agents/plugins", ".cursor/plugins", ".openclaw/plugins", ".hermes/plugins"):
        base = home / rel
        if base.is_dir():
            for child in base.iterdir():
                if child.is_dir() and not child.name.startswith(".") and has_plugin_manifest(child):
                    parsed = read_manifest_name_version(child)
                    names.add(parsed[0] if parsed else child.name)
    ip_doc = _read_json_dict(home / ".claude" / "plugins" / "installed_plugins.json")
    raw_plugins = ip_doc.get("plugins")
    if isinstance(raw_plugins, dict):
        for key in raw_plugins:
            names.add(str(key).split("@", 1)[0])
    for cache_root in (home / ".claude" / "plugins" / "cache", home / ".codex" / "plugins" / "cache"):
        if not cache_root.is_dir():
            continue
        for mkt in cache_root.iterdir():
            if not mkt.is_dir() or mkt.name.startswith(".") or mkt.name in _EXCLUDED_MARKETPLACES:
                continue
            for pkg in mkt.iterdir():
                if pkg.is_dir() and not pkg.name.startswith("."):
                    names.add(pkg.name)
    for local_root in (home / ".claude" / "plugins" / "local", home / ".codex" / "plugins" / "local"):
        if local_root.is_dir():
            for pkg in local_root.iterdir():
                if pkg.is_dir() and not pkg.name.startswith(".") and has_plugin_manifest(pkg):
                    names.add(pkg.name)
    return sorted(names)


def discover_external_installed_packages(user_home: Path) -> list[dict[str, object]]:
    """Discover globally installed plugins outside ~/.nyssa-ai/packages/lock.json (including Microsoft APM installs)."""
    home = user_home.resolve()
    apm_meta = _load_microsoft_apm_lock_meta(home)
    results: list[dict[str, object]] = []
    for pkg_name in _discover_candidate_names(home):
        host_rows: list[dict[str, object]] = []
        best_ver = "0.0.0"
        for host in SUPPORTED_APM_HOSTS:
            dst = resolve_installed_host_plugin_dir(home, host, pkg_name, is_project_scope=False)
            if dst is None:
                continue
            parsed = read_manifest_name_version(dst)
            ver = parsed[1] if parsed else "0.0.0"
            if _version_sort_key(ver) > _version_sort_key(best_ver):
                best_ver = ver
            skills_cnt = len(list((dst / "skills").glob("*/SKILL.md"))) if (dst / "skills").is_dir() else 0
            rules_cnt = len(list((dst / "rules").glob("*.md"))) if (dst / "rules").is_dir() else 0
            hooks_cnt = len(list((dst / "hooks").glob("*.py"))) if (dst / "hooks").is_dir() else 0
            host_rows.append({"host": host, "skills": skills_cnt, "rules": rules_cnt, "hooks": hooks_cnt, "mcp": 0, "status": "OK"})
        if not host_rows:
            continue
        repo_url, commit_sha = apm_meta.get(pkg_name, ("", ""))
        results.append(
            {
                "name": pkg_name,
                "version": best_ver,
                "source": f"apm:{repo_url}" if repo_url else "host-installed",
                "sha256": commit_sha,
                "pinned": False,
                "hosts": host_rows,
            }
        )
    return results


def deduplicate_shared_baseline_across_dirs(
    plugin_dirs: Sequence[Path],
    preferred_owner: str = "agent-skills",
) -> list[str]:
    """Prune duplicate rules/nyssa-baseline.md files across plugin_dirs, preferring preferred_owner as canonical keeper."""
    by_hash: dict[str, list[Path]] = {}
    for p_dir in sorted({p.resolve() for p in plugin_dirs if p.is_dir()}):
        rule = p_dir / "rules" / "nyssa-baseline.md"
        if not rule.is_file():
            continue
        digest = hashlib.sha256(rule.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        by_hash.setdefault(digest, []).append(rule)

    pruned: list[str] = []
    for rules in by_hash.values():
        if len(rules) <= 1:
            continue
        keeper = next((r for r in rules if r.parents[1].name == preferred_owner), rules[0])
        for rule in rules:
            if rule != keeper and rule.is_file():
                rule.unlink()
                pruned.append(rule.as_posix())
    return pruned
