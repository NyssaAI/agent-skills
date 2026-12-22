"""Responsibility: Manage per-skill enable/disable toggles, canonical ~/.nyssa-ai/packages/store/ snapshots, and selective host projection.
Public interface:
+-- apply_all_skill_projections()
+-- apply_skill_projection_for_package()
+-- build_skills_viewmodel()
+-- canonical_store_dir(scope_root, package_name, version)
+-- read_skill_toggles(user_home, repo_root)
+-- set_all_skills_enabled()
+-- set_skill_enabled()
`-- snapshot_package_to_store(package_dir)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil

from package_manager.host_inventory import resolve_installed_host_plugin_dir
from package_manager.host_merger import SUPPORTED_APM_HOSTS, host_plugin_dir
from package_manager.lockfile import PackageLockEntry, compute_tree_sha256, load_lockfile, save_lockfile

_EXCLUDED_STORE = frozenset({".git", ".temp", ".nyssa-ai", "__pycache__", ".pytest_cache", "test", "evals"})
_SKILL_COMPANION_RULES: dict[str, tuple[str, ...]] = {
    "write-like-me": ("rules/writing-voice.md",),
}
_FRONTMATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---", re.S)
_LEAD_TAG_RE = re.compile(r"^\*\*[A-Z0-9 _-]+\*\*\s*(?::|\u2014|--|-)\s*")


def canonical_store_dir(scope_root: Path, package_name: str, version: str) -> Path:
    """Return the canonical local store path (~/.nyssa-ai/packages/store/<pkg>@<version>)."""
    return scope_root.resolve() / ".nyssa-ai" / "packages" / "store" / f"{package_name}@{version}"


def _remove_tree_safe(target: Path) -> None:
    if not target.exists():
        return
    if target.is_file():
        target.unlink()
        return
    for dirpath, _, filenames in os.walk(target, topdown=False):
        cur = Path(dirpath)
        for fn in filenames:
            (cur / fn).unlink()
        cur.rmdir()


def snapshot_package_to_store(
    package_dir: Path,
    *,
    scope_root: Path,
    package_name: str,
    version: str,
) -> Path:
    """Copy a full unmodified package bundle into the canonical store before selective projection."""
    dst = canonical_store_dir(scope_root, package_name, version)
    _remove_tree_safe(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for dirpath, dirnames, filenames in os.walk(package_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in _EXCLUDED_STORE)
        rel_d = Path(dirpath).relative_to(package_dir)
        for fn in sorted(filenames):
            if fn.endswith(".pyc"):
                continue
            out_f = dst / rel_d / fn
            out_f.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(dirpath) / fn, out_f)
    return dst


def read_skill_toggles(user_home: Path, repo_root: Path | None = None) -> dict[str, bool]:
    """Read layered per-skill enabled booleans from Global and optional Project config.json."""
    roots = [user_home.resolve()]
    if repo_root is not None and repo_root.resolve() != user_home.resolve():
        roots.append(repo_root.resolve())
    toggles: dict[str, bool] = {}
    for root in roots:
        cfg_file = root / ".nyssa-ai" / "agent-skills" / "config.json"
        if not cfg_file.is_file():
            continue
        try:
            loaded: object = json.loads(cfg_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(loaded, dict) or not isinstance(loaded.get("skills"), dict):
            continue
        for k, v in loaded["skills"].items():
            if isinstance(v, bool):
                toggles[str(k)] = v
            elif isinstance(v, dict) and isinstance(v.get("enabled"), bool):
                toggles[str(k)] = bool(v["enabled"])
    if "manage-vault" not in toggles and "para-vault" in toggles:
        toggles["manage-vault"] = toggles["para-vault"]
    return toggles


def _write_global_skill_toggles(user_home: Path, updates: dict[str, bool]) -> Path:
    cfg_path = user_home.resolve() / ".nyssa-ai" / "agent-skills" / "config.json"
    doc: dict[str, object] = {}
    if cfg_path.is_file():
        try:
            loaded: object = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                doc = {str(k): v for k, v in loaded.items()}
        except (OSError, json.JSONDecodeError):
            doc = {}
    raw_skills = doc.get("skills")
    skills_map: dict[str, object] = {str(k): v for k, v in raw_skills.items()} if isinstance(raw_skills, dict) else {}
    for s_name, is_on in updates.items():
        cur_entry = skills_map.get(s_name)
        merged = {str(k): v for k, v in cur_entry.items()} if isinstance(cur_entry, dict) else {}
        merged["enabled"] = is_on
        skills_map[s_name] = merged
    doc["skills"] = skills_map
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return cfg_path


def _ensure_store_for_package(
    user_home: Path,
    package_name: str,
    version: str,
    *,
    repo_root: Path | None = None,
) -> Path | None:
    store_dir = canonical_store_dir(user_home, package_name, version)
    if (store_dir / "skills").is_dir() and any((store_dir / "skills").glob("*/SKILL.md")):
        return store_dir
    if package_name == "agent-skills":
        bundle_fallback = Path(__file__).resolve().parents[2]
        for candidate in (repo_root, bundle_fallback):
            if candidate is not None and (candidate / "skills" / "manage-file-operations" / "SKILL.md").is_file():
                return snapshot_package_to_store(candidate.resolve(), scope_root=user_home, package_name=package_name, version=version)
    best_host_dir: Path | None = None
    best_count = -1
    for h in SUPPORTED_APM_HOSTS:
        h_dir = resolve_installed_host_plugin_dir(user_home, h, package_name) or host_plugin_dir(user_home, h, package_name, is_project_scope=False)
        if (h_dir / "skills").is_dir():
            cnt = len(list((h_dir / "skills").glob("*/SKILL.md")))
            if cnt > best_count:
                best_count = cnt
                best_host_dir = h_dir
    if best_host_dir is not None and best_count > 0:
        return snapshot_package_to_store(best_host_dir, scope_root=user_home, package_name=package_name, version=version)
    return store_dir if store_dir.is_dir() else None


def apply_skill_projection_for_package(
    *,
    user_home: Path,
    package_name: str,
    version: str,
    repo_root: Path | None = None,
) -> list[str]:
    """Prune disabled skills/companion rules and restore enabled ones from canonical store across hosts."""
    home = user_home.resolve()
    store_dir = _ensure_store_for_package(home, package_name, version, repo_root=repo_root)
    if store_dir is None or not (store_dir / "skills").is_dir():
        return []

    toggles = read_skill_toggles(home, repo_root=None)
    locks = load_lockfile(home)
    lock_entry = locks.get(package_name)
    candidate_hosts = lock_entry.hosts if lock_entry is not None else SUPPORTED_APM_HOSTS
    pkg_skills = sorted(p.parent.name for p in (store_dir / "skills").glob("*/SKILL.md"))
    touched_hosts: list[str] = []

    for host in candidate_hosts:
        dst = resolve_installed_host_plugin_dir(home, host, package_name) or host_plugin_dir(home, host, package_name, is_project_scope=False)
        if not dst.is_dir():
            continue
        if package_name == "agent-skills" and "manage-vault" in pkg_skills:
            _remove_tree_safe(dst / "skills" / "para-vault")
        for slug in pkg_skills:
            is_on = toggles.get(slug, True)
            src_skill = store_dir / "skills" / slug
            dst_skill = dst / "skills" / slug
            if is_on:
                if not (dst_skill / "SKILL.md").is_file():
                    dst_skill.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(src_skill, dst_skill, dirs_exist_ok=True)
                for rel_rule in _SKILL_COMPANION_RULES.get(slug, ()):
                    src_rule = store_dir / rel_rule
                    dst_rule = dst / rel_rule
                    if src_rule.is_file() and not dst_rule.is_file():
                        dst_rule.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_rule, dst_rule)
            else:
                _remove_tree_safe(dst_skill)
                for rel_rule in _SKILL_COMPANION_RULES.get(slug, ()):
                    _remove_tree_safe(dst / rel_rule)

        p_json = dst / "plugin.json"
        if len(pkg_skills) == 1 and p_json.is_file():
            try:
                p_doc: object = json.loads(p_json.read_text(encoding="utf-8"))
                if isinstance(p_doc, dict):
                    typed_p = {str(k): v for k, v in p_doc.items()}
                    if not toggles.get(pkg_skills[0], True):
                        typed_p["disabled"] = True
                    else:
                        typed_p.pop("disabled", None)
                    p_json.write_text(json.dumps(typed_p, indent=2) + "\n", encoding="utf-8")
            except (OSError, json.JSONDecodeError):
                pass
        touched_hosts.append(host)

    if lock_entry is not None:
        new_digests = dict(lock_entry.host_digests)
        for host in lock_entry.hosts:
            dst = resolve_installed_host_plugin_dir(home, host, package_name) or host_plugin_dir(home, host, package_name, is_project_scope=False)
            if dst.is_dir():
                new_digests[host] = compute_tree_sha256(dst)
        locks[package_name] = PackageLockEntry(
            name=lock_entry.name,
            version=lock_entry.version,
            source=lock_entry.source,
            sha256=lock_entry.sha256,
            pinned=lock_entry.pinned,
            hosts=lock_entry.hosts,
            installed_at=lock_entry.installed_at,
            host_digests=new_digests,
        )
        save_lockfile(home, locks)
    return touched_hosts


def apply_all_skill_projections(*, user_home: Path, repo_root: Path | None = None) -> list[str]:
    """Re-apply configured skill toggles across all installed packages and refresh lock.json digests."""
    home = user_home.resolve()
    locks = load_lockfile(home)
    packages: dict[str, str] = {name: entry.version for name, entry in locks.items()}
    if "agent-skills" not in packages:
        packages["agent-skills"] = _detect_core_version(repo_root)
    synced: list[str] = []
    for pkg_name, ver in sorted(packages.items()):
        if apply_skill_projection_for_package(user_home=home, package_name=pkg_name, version=ver, repo_root=repo_root):
            synced.append(pkg_name)
    return synced


def _detect_core_version(repo_root: Path | None) -> str:
    for root in (repo_root, Path(__file__).resolve().parents[2]):
        if root is not None and (root / "plugin.json").is_file():
            try:
                doc: object = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
                if isinstance(doc, dict) and isinstance(doc.get("version"), str):
                    return str(doc["version"])
            except (OSError, json.JSONDecodeError):
                continue
    return "0.0.0"


def _parse_skill_meta(skill_md: Path, store_dir: Path, slug: str) -> tuple[str, int]:
    raw = skill_md.read_text(encoding="utf-8", errors="ignore")
    m = _FRONTMATTER_RE.match(raw)
    fm_block = m.group(1) if m else raw[:600]
    flat = " ".join(line.strip() for line in fm_block.splitlines() if not line.strip().startswith(("name:", "description:", "allowed-tools:", "- ")))
    for stop_tag in ("USE FOR:", "INVOKES:", "DO NOT USE FOR:", "Use when "):
        idx = flat.find(stop_tag)
        if idx > 0:
            flat = flat[:idx].strip()
    summary = _LEAD_TAG_RE.sub("", flat).strip().strip(">-").strip()
    rule_chars = sum(len((store_dir / r).read_text(encoding="utf-8", errors="ignore")) for r in _SKILL_COMPANION_RULES.get(slug, ()) if (store_dir / r).is_file())
    est_tokens = max(30, (len(fm_block) + rule_chars) // 4)
    return summary or f"Agent skill {slug}.", est_tokens


def set_skill_enabled(*, user_home: Path, skill_name: str, enabled: bool, repo_root: Path | None = None) -> dict[str, object]:
    """Persist a skill toggle in Global config.json, selectively project across hosts, and refresh lock.json."""
    clean = skill_name.strip()
    if not clean:
        return {"passed": False, "error": "Skill name is required."}
    cfg_path = _write_global_skill_toggles(user_home, {clean: enabled})
    synced_pkgs = apply_all_skill_projections(user_home=user_home, repo_root=repo_root)
    return {"passed": True, "skill": clean, "enabled": enabled, "config_path": str(cfg_path), "synced_packages": synced_pkgs}


def set_all_skills_enabled(*, user_home: Path, enabled: bool, repo_root: Path | None = None) -> dict[str, object]:
    """Enable or disable all discovered skills in one atomic update."""
    vm = build_skills_viewmodel(user_home=user_home, repo_root=repo_root)
    raw_list = vm.get("skills")
    names = [str(s["name"]) for s in raw_list if isinstance(s, dict) and "name" in s] if isinstance(raw_list, list) else []
    cfg_path = _write_global_skill_toggles(user_home, {n: enabled for n in names})
    synced_pkgs = apply_all_skill_projections(user_home=user_home, repo_root=repo_root)
    return {"passed": True, "enabled": enabled, "updated_skills": names, "config_path": str(cfg_path), "synced_packages": synced_pkgs}


def build_skills_viewmodel(*, user_home: Path, repo_root: Path | None = None) -> dict[str, object]:
    """Build the 1st-tab Skills configurator view-model with token estimates and companion rule metadata."""
    home = user_home.resolve()
    toggles = read_skill_toggles(home, repo_root=None)
    locks = load_lockfile(home)
    pkg_versions: dict[str, tuple[str, tuple[str, ...]]] = {
        name: (entry.version, entry.hosts) for name, entry in locks.items()
    }
    if "agent-skills" not in pkg_versions:
        active_hosts = tuple(h for h in SUPPORTED_APM_HOSTS if resolve_installed_host_plugin_dir(home, h, "agent-skills") is not None)
        pkg_versions["agent-skills"] = (_detect_core_version(repo_root), active_hosts or ("antigravity", "claude-code", "codex", "cursor"))

    ordered_pkgs = ["agent-skills", *sorted(k for k in pkg_versions if k != "agent-skills")]
    rows: list[dict[str, object]] = []
    active_tokens = 0
    saved_tokens = 0
    enabled_cnt = 0

    for pkg_name in ordered_pkgs:
        ver, hosts = pkg_versions[pkg_name]
        store_dir = _ensure_store_for_package(home, pkg_name, ver, repo_root=repo_root)
        if store_dir is None or not (store_dir / "skills").is_dir():
            continue
        for skill_md in sorted((store_dir / "skills").glob("*/SKILL.md")):
            slug = skill_md.parent.name
            is_on = toggles.get(slug, True)
            summary, est_tok = _parse_skill_meta(skill_md, store_dir, slug)
            rules = list(_SKILL_COMPANION_RULES.get(slug, ()))
            if is_on:
                enabled_cnt += 1
                active_tokens += est_tok
            else:
                saved_tokens += est_tok
            rows.append(
                {
                    "name": slug,
                    "package": pkg_name,
                    "version": ver,
                    "enabled": is_on,
                    "summary": summary,
                    "companion_rules": rules,
                    "estimated_tokens": est_tok,
                    "hosts": list(hosts),
                }
            )

    return {
        "total_count": len(rows),
        "enabled_count": enabled_cnt,
        "disabled_count": len(rows) - enabled_cnt,
        "active_tokens": active_tokens,
        "saved_tokens": saved_tokens,
        "config_path": str(home / ".nyssa-ai" / "agent-skills" / "config.json"),
        "skills": rows,
    }
