"""Responsibility: Normalize GitHub shorthand specs, extract cross-host plugin manifests, and filter single skills from multi-skill repos.
Public interface:
+-- normalize_package_spec(spec)
+-- read_any_plugin_manifest(pkg_root, fallback_name, fallback_version)
`-- stage_package_projection(pkg_root, staging_dir)
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil

_GH_SHORTHAND_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:@[A-Za-z0-9_./-]+)?$")
_MANIFEST_CANDIDATES: tuple[str, ...] = (
    "plugin.json",
    ".claude-plugin/plugin.json",
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
)


def normalize_package_spec(spec: str) -> str:
    """Convert '<owner>/<repo>[@ref]' shorthand (matching npx skills add) into 'github:<owner>/<repo>[@ref]'."""
    clean = spec.strip()
    if Path(clean).exists() or clean.startswith(("github:", "local:", "registry:")):
        return clean
    if _GH_SHORTHAND_RE.match(clean):
        return f"github:{clean}"
    return clean


def _sanitize_manifest(raw: dict[str, object], *, name_override: str | None, fallback_name: str, fallback_version: str) -> dict[str, object]:
    out: dict[str, object] = {
        "name": name_override or str(raw.get("name") or fallback_name),
        "version": str(raw.get("version") or fallback_version),
        "description": str(raw.get("description") or f"Agent skill package {name_override or fallback_name}."),
    }
    raw_author = raw.get("author")
    if isinstance(raw_author, str) and raw_author.strip():
        out["author"] = raw_author.strip()
    elif isinstance(raw_author, dict) and isinstance(raw_author.get("name"), str):
        author_obj: dict[str, str] = {"name": str(raw_author["name"])}
        raw_url = raw_author.get("url")
        if isinstance(raw_url, str) and raw_url.startswith("https://"):
            author_obj["url"] = raw_url
        out["author"] = author_obj
    for url_key in ("homepage", "repository"):
        val = raw.get(url_key)
        if isinstance(val, str) and val.startswith("https://"):
            out[url_key] = val
    for extra_key in ("license", "keywords", "mcpServers"):
        if extra_key in raw:
            out[extra_key] = raw[extra_key]
    return out


def read_any_plugin_manifest(pkg_root: Path, fallback_name: str, fallback_version: str) -> dict[str, object]:
    """Read plugin metadata from root plugin.json or .claude-plugin/.codex-plugin/.cursor-plugin manifests."""
    for rel in _MANIFEST_CANDIDATES:
        candidate = pkg_root / rel
        if candidate.is_file():
            try:
                loaded: object = json.loads(candidate.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    typed = {str(k): v for k, v in loaded.items()}
                    return _sanitize_manifest(typed, name_override=None, fallback_name=fallback_name, fallback_version=fallback_version)
            except (OSError, json.JSONDecodeError):
                continue
    return _sanitize_manifest({}, name_override=None, fallback_name=fallback_name, fallback_version=fallback_version)


def stage_package_projection(
    pkg_root: Path,
    staging_dir: Path,
    *,
    fallback_name: str,
    fallback_version: str,
    subskill: str | None = None,
) -> tuple[Path, str, str]:
    """Stage a host-ready package directory, optionally isolating one subskill (e.g. --skill langfuse)."""
    base_manifest = read_any_plugin_manifest(pkg_root, fallback_name, fallback_version)
    ver = str(base_manifest.get("version") or fallback_version)

    if subskill and subskill.strip():
        slug = subskill.strip()
        skill_src = pkg_root / "skills" / slug
        if not (skill_src / "SKILL.md").is_file():
            alt = pkg_root / slug
            skill_src = alt if (alt / "SKILL.md").is_file() else skill_src
        if not (skill_src / "SKILL.md").is_file():
            raise FileNotFoundError(f"Subskill '{slug}' (skills/{slug}/SKILL.md) not found in '{pkg_root.name}'.")

        filtered = staging_dir / f"filtered_{slug}"
        target_skill_dir = filtered / "skills" / slug
        target_skill_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(skill_src, target_skill_dir, dirs_exist_ok=True)
        for license_name in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
            lic = pkg_root / license_name
            if lic.is_file():
                shutil.copy2(lic, filtered / license_name)
                break
        sub_manifest = _sanitize_manifest(base_manifest, name_override=slug, fallback_name=slug, fallback_version=ver)
        (filtered / "plugin.json").write_text(json.dumps(sub_manifest, indent=2) + "\n", encoding="utf-8")
        return filtered, slug, ver

    pkg_name = str(base_manifest.get("name") or fallback_name)
    if (pkg_root / "plugin.json").is_file():
        return pkg_root, pkg_name, ver

    normalized = staging_dir / f"normalized_{pkg_name}"
    shutil.copytree(pkg_root, normalized, dirs_exist_ok=True)
    (normalized / "plugin.json").write_text(json.dumps(base_manifest, indent=2) + "\n", encoding="utf-8")
    return normalized, pkg_name, ver
