"""Responsibility: Resolve, install, update, pin, verify, list, and remove APM packages across coding hosts with SHA-256 lockfiles.
Public interface:
+-- install_package(spec)
+-- list_packages()
+-- pin_package(package_name)
+-- remove_package(package_name)
+-- update_package(package_name)
`-- verify_packages()
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import tarfile
import tempfile
import urllib.request

from package_manager.hook_projector import apply_hook_projections
from package_manager.host_inventory import discover_external_installed_packages, resolve_installed_host_plugin_dir
from package_manager.host_merger import SUPPORTED_APM_HOSTS, apply_host_merge, host_plugin_dir, remove_host_package
from package_manager.lockfile import PackageLockEntry, compute_tree_sha256, load_lockfile, save_lockfile
from package_manager.skill_filter import normalize_package_spec, read_any_plugin_manifest, stage_package_projection
from package_manager.skill_toggles import apply_skill_projection_for_package, snapshot_package_to_store

_GH_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_GH_REF_RE = re.compile(r"^[A-Za-z0-9_./-]+$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _extract_safe_tar(archive_file: Path, dest_dir: Path) -> None:
    resolved_dest = dest_dir.resolve()
    with tarfile.open(archive_file, "r:gz") as tar:
        for member in tar.getmembers():
            target = (resolved_dest / member.name).resolve()
            target.relative_to(resolved_dest)
        tar.extractall(resolved_dest, filter="data")


def _resolve_source_to_staging(
    spec: str,
    staging_dir: Path,
    *,
    version: str | None = None,
    catalog_path: Path | None = None,
) -> tuple[Path, str, str, str]:
    """Return (extracted_dir, pkg_name, resolved_version, canonical_source_label)."""
    clean_spec = normalize_package_spec(spec)
    local_candidate = Path(clean_spec)
    if local_candidate.is_dir():
        meta = read_any_plugin_manifest(local_candidate, local_candidate.name, version or "0.1.0")
        return local_candidate.resolve(), str(meta.get("name", local_candidate.name)), str(meta.get("version", version or "0.1.0")), f"local:{local_candidate.resolve().as_posix()}"

    if clean_spec.startswith("github:"):
        gh_spec = clean_spec[len("github:") :]
        repo_part, _, ref_part = gh_spec.partition("@")
        tag = version or ref_part or "main"
        if not _GH_REPO_RE.fullmatch(repo_part) or ".." in repo_part.split("/") or not _GH_REF_RE.fullmatch(tag) or ".." in tag:
            raise ValueError(f"Invalid GitHub package specifier '{clean_spec}'.")
        url = f"https://codeload.github.com/{repo_part}/tar.gz/{tag}"
        tar_dest = staging_dir / "github.tar.gz"
        with urllib.request.urlopen(url, timeout=30) as resp:  # noqa: S310
            tar_dest.write_bytes(resp.read())
        unpack = staging_dir / "gh_unpacked"
        unpack.mkdir(parents=True, exist_ok=True)
        _extract_safe_tar(tar_dest, unpack)
        subdirs = [p for p in unpack.iterdir() if p.is_dir()]
        pkg_root = subdirs[0] if len(subdirs) == 1 else unpack
        meta = read_any_plugin_manifest(pkg_root, repo_part.split("/")[-1], tag.lstrip("v") or "0.1.0")
        pkg_name = str(meta.get("name", repo_part.split("/")[-1]))
        ver = str(meta.get("version", tag.lstrip("v")))
        return pkg_root, pkg_name, ver, f"github:{repo_part}@{tag}"

    # Catalog lookup
    pkg_name_req, _, ver_req = clean_spec.partition("@")
    desired_ver = version or (ver_req if ver_req else None)
    if catalog_path is None or not catalog_path.is_file():
        raise FileNotFoundError(f"Catalog registry not found for '{spec}'.")
    cat_doc: object = json.loads(catalog_path.read_text(encoding="utf-8"))
    if not isinstance(cat_doc, dict) or not isinstance(cat_doc.get("packages"), dict):
        raise ValueError("Invalid catalog.json structure.")
    pkgs = cat_doc["packages"]
    assert isinstance(pkgs, dict)
    pkg_entry = pkgs.get(pkg_name_req)
    if not isinstance(pkg_entry, dict):
        raise KeyError(f"Package '{pkg_name_req}' not found in catalog.")
    chosen_ver = desired_ver or str(pkg_entry.get("latest", ""))
    vers = pkg_entry.get("versions")
    if not isinstance(vers, dict) or chosen_ver not in vers:
        raise KeyError(f"Version '{chosen_ver}' not found for '{pkg_name_req}'.")
    ver_info = vers[chosen_ver]
    if not isinstance(ver_info, dict):
        raise ValueError("Invalid version record in catalog.")
    raw_arc = str(ver_info.get("archive_path") or "").strip()
    if not raw_arc or ".." in Path(raw_arc).parts or not raw_arc.endswith((".tar.gz", ".tgz")):
        raise ValueError(f"Invalid catalog archive_path for '{pkg_name_req}@{chosen_ver}'.")
    cat_dir = catalog_path.parent.resolve()
    arc_cand = Path(raw_arc)
    arc_path = (arc_cand if arc_cand.is_absolute() else (cat_dir / arc_cand)).resolve()
    if not arc_cand.is_absolute():
        arc_path.relative_to(cat_dir)
    if arc_path.is_symlink() or not arc_path.is_file():
        raise FileNotFoundError(f"Catalog archive file missing for '{pkg_name_req}@{chosen_ver}'.")
    expected_arc_sha = str(ver_info.get("archive_sha256") or "").strip().lower()
    if not _SHA256_RE.fullmatch(expected_arc_sha):
        raise ValueError(f"Catalog archive_sha256 is required for '{pkg_name_req}@{chosen_ver}'.")
    actual_arc_sha = hashlib.sha256(arc_path.read_bytes()).hexdigest()
    if actual_arc_sha != expected_arc_sha:
        raise ValueError(f"Catalog archive SHA-256 mismatch for '{pkg_name_req}@{chosen_ver}'.")

    unpack = staging_dir / "cat_unpacked"
    unpack.mkdir(parents=True, exist_ok=True)
    _extract_safe_tar(arc_path, unpack)
    return unpack, pkg_name_req, chosen_ver, f"registry:{pkg_name_req}@{chosen_ver}"


def install_package(
    spec: str,
    *,
    user_home: Path,
    target_workspace: Path | None = None,
    vault_root: Path | None = None,
    catalog_path: Path | None = None,
    hosts: Sequence[str] = ("antigravity", "claude-code", "codex", "cursor", "hermes"),
    pin: bool = False,
    version: str | None = None,
    subskill: str | None = None,
) -> dict[str, object]:
    """Resolve, SHA-256 verify, and install a package across target hosts."""
    resolved_home = user_home.resolve()
    is_project = target_workspace is not None
    scope_root = target_workspace.resolve() if target_workspace is not None else resolved_home

    if vault_root is not None and scope_root == vault_root.resolve():
        return {"passed": False, "error": "Refusing to install APM packages or .nyssa-ai/ lockfiles inside vault_root."}
    if (scope_root / "0-inbox").is_dir() and (scope_root / "4-archives").is_dir():
        return {"passed": False, "error": "Target workspace appears to be a PARA vault_root; refusing .nyssa-ai/ package writes."}

    active_hosts = tuple(h for h in hosts if h in SUPPORTED_APM_HOSTS)
    tmp_base = resolved_home / ".nyssa-ai" / "agent-skills" / "runtime"
    tmp_base.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=tmp_base) as tmp_str:
        staging_path = Path(tmp_str)
        try:
            raw_dir, raw_name, raw_ver, src_label = _resolve_source_to_staging(
                spec,
                staging_path,
                version=version,
                catalog_path=catalog_path,
            )
            if is_project and raw_dir.resolve() == scope_root:
                return {"passed": False, "error": "Refusing to self-load package inside its own source repo_root."}
            src_dir, pkg_name, resolved_ver = stage_package_projection(
                raw_dir,
                staging_path,
                fallback_name=raw_name,
                fallback_version=raw_ver,
                subskill=subskill,
            )
            if subskill and subskill.strip():
                src_label = f"{src_label}#skill={subskill.strip()}"
        except (OSError, KeyError, ValueError) as exc:
            return {"passed": False, "error": str(exc)}

        tree_sha = compute_tree_sha256(src_dir)
        if not is_project:
            snapshot_package_to_store(src_dir, scope_root=scope_root, package_name=pkg_name, version=resolved_ver)
        merge_res = apply_host_merge(
            package_dir=src_dir,
            package_name=pkg_name,
            user_home=resolved_home,
            scope_root=scope_root,
            hosts=active_hosts,
            is_project_scope=is_project,
        )
        raw_digests = merge_res.get("host_digests")
        h_digests = {str(k): str(v) for k, v in raw_digests.items()} if isinstance(raw_digests, dict) else {}

        locks = load_lockfile(scope_root)
        locks[pkg_name] = PackageLockEntry(
            name=pkg_name,
            version=resolved_ver,
            source=src_label,
            sha256=tree_sha,
            pinned=pin,
            hosts=active_hosts,
            installed_at=datetime.now(timezone.utc).isoformat(),
            host_digests=h_digests,
        )
        l_path = save_lockfile(scope_root, locks)
        if not is_project:
            apply_skill_projection_for_package(user_home=resolved_home, package_name=pkg_name, version=resolved_ver)
            apply_hook_projections(user_home=resolved_home, repo_root=None, hosts=active_hosts, plugin=pkg_name)
        return {
            "passed": True,
            "name": pkg_name,
            "version": resolved_ver,
            "sha256": tree_sha,
            "pinned": pin,
            "hosts": list(active_hosts),
            "lockfile": str(l_path),
            "backup_dir": merge_res.get("backup_dir"),
        }


def pin_package(
    package_name: str,
    *,
    user_home: Path,
    target_workspace: Path | None = None,
    pinned: bool = True,
) -> dict[str, object]:
    """Pin or unpin an installed package in lock.json."""
    scope_root = target_workspace.resolve() if target_workspace is not None else user_home.resolve()
    locks = load_lockfile(scope_root)
    if package_name not in locks:
        return {"passed": False, "error": f"Package '{package_name}' is not installed."}
    cur = locks[package_name]
    locks[package_name] = PackageLockEntry(
        name=cur.name,
        version=cur.version,
        source=cur.source,
        sha256=cur.sha256,
        pinned=pinned,
        hosts=cur.hosts,
        installed_at=cur.installed_at,
        host_digests=cur.host_digests,
    )
    save_lockfile(scope_root, locks)
    return {"passed": True, "name": package_name, "pinned": pinned}


def update_package(
    package_name: str,
    *,
    user_home: Path,
    target_workspace: Path | None = None,
    catalog_path: Path | None = None,
) -> dict[str, object]:
    """Update an unpinned package to the latest catalog version."""
    scope_root = target_workspace.resolve() if target_workspace is not None else user_home.resolve()
    locks = load_lockfile(scope_root)
    if package_name not in locks:
        return {"passed": False, "skipped_pinned": False, "error": f"Package '{package_name}' is not installed."}
    cur = locks[package_name]
    if cur.pinned:
        return {
            "passed": True,
            "skipped_pinned": True,
            "name": package_name,
            "version": cur.version,
            "message": f"Package '{package_name}' is pinned at {cur.version}; unpin first to update.",
        }
    src_base, _, sub_part = cur.source.partition("#skill=")
    target_spec = src_base if src_base.startswith("github:") else package_name
    res = install_package(
        target_spec,
        user_home=user_home,
        target_workspace=target_workspace,
        catalog_path=catalog_path,
        hosts=cur.hosts,
        pin=False,
        subskill=sub_part or None,
    )
    return {**res, "skipped_pinned": False}


def verify_packages(
    *,
    user_home: Path,
    target_workspace: Path | None = None,
) -> dict[str, object]:
    """Verify every installed host projection matches its recorded SHA-256 digest in lock.json."""
    is_project = target_workspace is not None
    scope_root = target_workspace.resolve() if target_workspace is not None else user_home.resolve()
    locks = load_lockfile(scope_root)
    drifted: list[dict[str, str]] = []
    for pkg_name, entry in sorted(locks.items()):
        for host, expected_sha in sorted(entry.host_digests.items()):
            dst = host_plugin_dir(scope_root, host, pkg_name, is_project_scope=is_project)
            actual_sha = compute_tree_sha256(dst)
            if actual_sha != expected_sha:
                drifted.append({"package": pkg_name, "host": host, "expected_sha256": expected_sha, "actual_sha256": actual_sha})
    return {"passed": len(drifted) == 0, "checked_packages": len(locks), "drift": drifted}


def remove_package(
    package_name: str,
    *,
    user_home: Path,
    target_workspace: Path | None = None,
) -> dict[str, object]:
    """Remove an installed package across hosts and delete its lock.json entry."""
    is_project = target_workspace is not None
    scope_root = target_workspace.resolve() if target_workspace is not None else user_home.resolve()
    locks = load_lockfile(scope_root)
    if package_name not in locks:
        return {"passed": False, "error": f"Package '{package_name}' is not installed."}
    entry = locks.pop(package_name)
    remove_host_package(
        package_name=package_name,
        scope_root=scope_root,
        hosts=entry.hosts,
        is_project_scope=is_project,
    )
    save_lockfile(scope_root, locks)
    return {"passed": True, "removed": package_name, "hosts": list(entry.hosts)}


def list_packages(
    *,
    user_home: Path,
    target_workspace: Path | None = None,
) -> list[dict[str, object]]:
    """List installed packages with lock status and per-host drift state."""
    is_project = target_workspace is not None
    scope_root = target_workspace.resolve() if target_workspace is not None else user_home.resolve()
    locks = load_lockfile(scope_root)
    results: list[dict[str, object]] = []
    for pkg_name, entry in sorted(locks.items()):
        host_rows: list[dict[str, object]] = []
        for host in entry.hosts:
            dst = resolve_installed_host_plugin_dir(scope_root, host, pkg_name, is_project_scope=is_project) or host_plugin_dir(
                scope_root, host, pkg_name, is_project_scope=is_project
            )
            skills_cnt = len(list((dst / "skills").glob("*/SKILL.md"))) if (dst / "skills").is_dir() else 0
            rules_cnt = len(list((dst / "rules").glob("*.md"))) if (dst / "rules").is_dir() else 0
            hooks_cnt = len(list((dst / "hooks").glob("*.py"))) if (dst / "hooks").is_dir() else 0
            ok = dst.is_dir() and compute_tree_sha256(dst) == entry.host_digests.get(host, "")
            host_rows.append({"host": host, "skills": skills_cnt, "rules": rules_cnt, "hooks": hooks_cnt, "mcp": 0, "status": "OK" if ok else "DRIFT"})
        results.append({"name": entry.name, "version": entry.version, "source": entry.source, "sha256": entry.sha256, "pinned": entry.pinned, "hosts": host_rows})
    if not is_project:
        for ext in discover_external_installed_packages(scope_root):
            if str(ext.get("name", "")) not in locks:
                results.append(ext)
    return results
