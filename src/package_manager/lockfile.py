"""Responsibility: Manage SHA-256 cryptographic tree digests and Global/Project lock.json records for APM packages.
Public interface:
+-- PackageLockEntry
+-- compute_tree_sha256(directory)
+-- load_lockfile(scope_root)
+-- lockfile_path(scope_root)
`-- save_lockfile(scope_root, entries)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path

_EXCLUDED_HASH_PARTS = frozenset({".git", ".temp", ".nyssa-ai", "__pycache__", ".pytest_cache", "node_modules"})


@dataclass(frozen=True)
class PackageLockEntry:
    """Cryptographic lockfile entry for an installed multi-host agent package."""

    name: str
    version: str
    source: str
    sha256: str
    pinned: bool
    hosts: tuple[str, ...]
    installed_at: str
    host_digests: dict[str, str]


def lockfile_path(scope_root: Path) -> Path:
    """Return canonical .nyssa-ai/packages/lock.json path for Global or Project scope."""
    return scope_root.resolve() / ".nyssa-ai" / "packages" / "lock.json"


def compute_tree_sha256(directory: Path) -> str:
    """Compute a deterministic SHA-256 tree digest across regular files under directory."""
    resolved = directory.resolve()
    hasher = hashlib.sha256()
    if not resolved.is_dir():
        return hasher.hexdigest()

    records: list[tuple[str, bytes]] = []
    for dirpath, dirnames, filenames in os.walk(resolved):
        dirnames[:] = sorted(d for d in dirnames if d not in _EXCLUDED_HASH_PARTS)
        for fname in sorted(filenames):
            if fname.endswith(".pyc"):
                continue
            fpath = Path(dirpath) / fname
            if fpath.is_file():
                rel = fpath.relative_to(resolved).as_posix()
                raw = fpath.read_bytes().replace(b"\r\n", b"\n")
                records.append((rel, raw))

    for rel, raw in sorted(records, key=lambda item: item[0]):
        hasher.update(rel.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(hashlib.sha256(raw).digest())
        hasher.update(b"\n")
    return hasher.hexdigest()


def load_lockfile(scope_root: Path) -> dict[str, PackageLockEntry]:
    """Load locked package entries keyed by package name."""
    l_path = lockfile_path(scope_root)
    if not l_path.is_file():
        return {}
    try:
        loaded: object = json.loads(l_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(loaded, dict):
        return {}
    raw_pkgs = loaded.get("packages")
    if not isinstance(raw_pkgs, dict):
        return {}

    entries: dict[str, PackageLockEntry] = {}
    for pkg_name, val in raw_pkgs.items():
        if not isinstance(val, dict):
            continue
        raw_hosts = val.get("hosts")
        hosts = tuple(str(h) for h in raw_hosts) if isinstance(raw_hosts, list) else ()
        raw_digests = val.get("host_digests")
        digests = (
            {str(k): str(v) for k, v in raw_digests.items()}
            if isinstance(raw_digests, dict)
            else {}
        )
        entries[str(pkg_name)] = PackageLockEntry(
            name=str(val.get("name", pkg_name)),
            version=str(val.get("version", "0.0.0")),
            source=str(val.get("source", "")),
            sha256=str(val.get("sha256", "")),
            pinned=bool(val.get("pinned", False)),
            hosts=hosts,
            installed_at=str(val.get("installed_at", "")),
            host_digests=digests,
        )
    return entries


def save_lockfile(scope_root: Path, entries: Mapping[str, PackageLockEntry]) -> Path:
    """Persist package lock entries deterministically to .nyssa-ai/packages/lock.json."""
    l_path = lockfile_path(scope_root)
    l_path.parent.mkdir(parents=True, exist_ok=True)
    doc: dict[str, object] = {
        "schemaVersion": 1,
        "packages": {name: asdict(entries[name]) for name in sorted(entries)},
    }
    l_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return l_path
