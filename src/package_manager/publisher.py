"""Responsibility: Scaffold compliant multi-host agent packages, enforce fail-closed security hygiene, and publish SHA-256 catalog entries.
Public interface:
+-- pack_package(package_dir)
+-- publish_to_catalog(package_dir)
`-- scaffold_package(target_dir)
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tarfile

from package_manager.lockfile import compute_tree_sha256

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("langfuse-secret", re.compile(r"\bsk-lf-[A-Za-z0-9\-_]{10,}\b")),
    ("posthog-key", re.compile(r"\bphc_[A-Za-z0-9]{12,}\b")),
    ("github-pat", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("openai-secret", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{24,}\b")),
)
_LOCAL_PATH_RE = re.compile(r"(?:[A-Za-z]:\\Users\\|/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/)")
_MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
_FORBIDDEN_DIRS = frozenset({".nyssa-ai", ".temp", ".agents", ".hermes", "artifacts"})


def scaffold_package(
    target_dir: Path,
    *,
    package_name: str,
    version: str = "0.1.0",
    description: str = "Cross-host agent skill package.",
) -> dict[str, object]:
    """Scaffold a compliant multi-host hybrid package skeleton."""
    resolved = target_dir.resolve()
    slug = re.sub(r"[^a-z0-9-]+", "-", package_name.strip().lower()).strip("-") or "agent-package"
    resolved.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, object] = {
        "name": slug,
        "version": version,
        "description": description,
        "license": "Apache-2.0",
        "author": {"name": "NyssaAI"},
        "skills": "./skills/",
        "rules": "./rules/",
    }
    (resolved / "plugin.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    skill_dir = resolved / "skills" / slug
    (skill_dir / "references").mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: {slug}\ndescription: {description}\n---\n\n"
        f"# {slug}\n\n"
        "> [!IMPORTANT] Scope Directive\n"
        f"> Primary entrypoint for `{slug}`.\n\n"
        "## Workflow\n\n"
        "Follow [guide-overview.md](references/guide-overview.md).\n\n"
        "## Verification\n\n"
        "- [ ] Confirm expected outputs and clean validation.\n",
        encoding="utf-8",
    )
    (skill_dir / "references" / "guide-overview.md").write_text(
        f"# {slug} Overview\n\n"
        "> [!IMPORTANT] Scope Directive\n"
        f"> Reference guide for `{slug}`.\n\n"
        "Keep references relative inside the skill directory.\n",
        encoding="utf-8",
    )

    rules_dir = resolved / "rules"
    rules_dir.mkdir(parents=True, exist_ok=True)
    (rules_dir / f"{slug}.md").write_text(
        f"---\ntrigger: always_on\ndescription: Guardrails for {slug}.\n---\n\n"
        f"# {slug} Rule\n\n"
        "> [!IMPORTANT] Scope Directive\n"
        f"> Always-on rule for `{slug}`.\n\n"
        "- Follow deterministic validation checks.\n",
        encoding="utf-8",
    )
    return {"passed": True, "package_dir": str(resolved), "name": slug, "version": version}


def _audit_package_hygiene(package_dir: Path) -> list[str]:
    findings: list[str] = []
    p_json = package_dir / "plugin.json"
    if not p_json.is_file():
        findings.append("Missing root plugin.json manifest.")

    for bad_dir in _FORBIDDEN_DIRS:
        if (package_dir / bad_dir).exists():
            findings.append(f"Forbidden directory '{bad_dir}/' present in package source.")

    for dirpath, dirnames, filenames in os.walk(package_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in {".git", "__pycache__", ".pytest_cache"})
        for fname in sorted(filenames):
            fpath = Path(dirpath) / fname
            rel = fpath.relative_to(package_dir).as_posix()
            raw = fpath.read_bytes()
            if b"\x00" in raw:
                continue
            text = raw.decode("utf-8", errors="ignore")
            for label, pat in _SECRET_PATTERNS:
                if pat.search(text):
                    findings.append(f"Secret leak ({label}) detected in '{rel}'.")
            if _LOCAL_PATH_RE.search(text):
                findings.append(f"Machine-local path leak detected in '{rel}'.")
            if rel.startswith("skills/") and fname.lower().endswith(".md"):
                skill_root = package_dir / "skills" / Path(rel).parts[1]
                for target in _MD_LINK_RE.findall(text):
                    if "://" in target or target.startswith("#"):
                        continue
                    clean_t = target.split("#", 1)[0]
                    if not clean_t:
                        continue
                    dest = (fpath.parent / clean_t).resolve()
                    try:
                        dest.relative_to(skill_root.resolve())
                    except ValueError:
                        findings.append(f"Skill-escaping link '{target}' in '{rel}'.")
    return findings


def pack_package(package_dir: Path, *, output_dir: Path) -> dict[str, object]:
    """Audit package hygiene and build a deterministic .tar.gz archive + SHA-256 digest."""
    resolved = package_dir.resolve()
    findings = _audit_package_hygiene(resolved)
    if findings:
        return {"passed": False, "findings": findings, "archive_path": None, "sha256": None}

    manifest: object = json.loads((resolved / "plugin.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        return {"passed": False, "findings": ["Invalid plugin.json object."], "archive_path": None, "sha256": None}
    name = str(manifest.get("name", resolved.name))
    version = str(manifest.get("version", "0.1.0"))

    out = output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    archive_path = out / f"{name}-{version}.tar.gz"

    with tarfile.open(archive_path, "w:gz") as tar:
        for dirpath, dirnames, filenames in os.walk(resolved):
            dirnames[:] = sorted(d for d in dirnames if d not in {".git", "__pycache__", ".pytest_cache"})
            for fname in sorted(filenames):
                if fname.endswith(".pyc"):
                    continue
                fpath = Path(dirpath) / fname
                arcname = fpath.relative_to(resolved).as_posix()
                tar.add(fpath, arcname=arcname)

    archive_sha = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    tree_sha = compute_tree_sha256(resolved)
    return {
        "passed": True,
        "name": name,
        "version": version,
        "description": str(manifest.get("description", "")),
        "archive_path": str(archive_path),
        "archive_sha256": archive_sha,
        "tree_sha256": tree_sha,
        "findings": [],
    }


def publish_to_catalog(
    package_dir: Path,
    *,
    catalog_path: Path,
    output_dir: Path,
) -> dict[str, object]:
    """Pack a verified package and upsert its versioned entry into a JSON catalog registry."""
    packed = pack_package(package_dir, output_dir=output_dir)
    if not packed.get("passed"):
        return packed

    c_path = catalog_path.resolve()
    catalog: dict[str, object] = {"schemaVersion": 1, "packages": {}}
    if c_path.is_file():
        try:
            loaded: object = json.loads(c_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                catalog = {str(k): v for k, v in loaded.items()}
        except (OSError, json.JSONDecodeError):
            catalog = {"schemaVersion": 1, "packages": {}}

    raw_pkgs = catalog.get("packages")
    pkgs_map: dict[str, object] = {str(k): v for k, v in raw_pkgs.items()} if isinstance(raw_pkgs, dict) else {}
    pkg_name = str(packed["name"])
    ver = str(packed["version"])

    cur_pkg = pkgs_map.get(pkg_name)
    pkg_record: dict[str, object] = {str(k): v for k, v in cur_pkg.items()} if isinstance(cur_pkg, dict) else {"versions": {}}
    raw_vers = pkg_record.get("versions")
    vers_map: dict[str, object] = {str(k): v for k, v in raw_vers.items()} if isinstance(raw_vers, dict) else {}

    vers_map[ver] = {
        "version": ver,
        "description": packed["description"],
        "archive_path": packed["archive_path"],
        "archive_sha256": packed["archive_sha256"],
        "tree_sha256": packed["tree_sha256"],
        "published_at": datetime.now(timezone.utc).isoformat(),
    }
    pkg_record["latest"] = ver
    pkg_record["description"] = packed["description"]
    pkg_record["versions"] = vers_map
    pkgs_map[pkg_name] = pkg_record
    catalog["packages"] = pkgs_map

    c_path.parent.mkdir(parents=True, exist_ok=True)
    c_path.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    return {**packed, "catalog_path": str(c_path)}
