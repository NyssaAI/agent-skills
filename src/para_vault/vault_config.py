"""Responsibility: Resolve layered PARA vault validation configuration across user_home and repo_root.
Public interface:
+-- DEFAULT_IGNORED_DOT_DIRS
+-- VaultConfig
|   +-- ignored_dot_dirs
|   +-- required_areas
|   +-- required_resources
|   `-- seed_indexes
+-- load_vault_config(config_path, repo_root, user_home)
`-- vault_config(config_path, repo_root, user_home)
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re

from para_vault.vault_report import REQUIRED_AREA_DIRS, REQUIRED_RESOURCE_DIRS

DEFAULT_IGNORED_DOT_DIRS: frozenset[str] = frozenset({
    ".temp",
    ".git",
    ".obsidian",
    ".trash",
})

_KEBAB_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass(frozen=True)
class VaultConfig:
    """Active PARA vault validation and scaffolding configuration."""

    required_areas: tuple[str, ...] = REQUIRED_AREA_DIRS
    required_resources: tuple[str, ...] = REQUIRED_RESOURCE_DIRS
    seed_indexes: bool = True
    ignored_dot_dirs: frozenset[str] = DEFAULT_IGNORED_DOT_DIRS


def _extract_para_payload(raw: dict[str, object]) -> dict[str, object] | None:
    for key in ("paraVault", "para_vault"):
        nested = raw.get(key)
        if isinstance(nested, dict):
            return nested
    if any(
        key in raw
        for key in (
            "extraRequiredAreas",
            "extra_required_areas",
            "extraRequiredResources",
            "extra_required_resources",
            "seedIndexes",
            "seed_indexes",
        )
    ):
        return raw
    return None


def _collect_valid_slugs(payload: dict[str, object], *keys: str) -> list[str]:
    collected: list[str] = []
    for key in keys:
        raw_val = payload.get(key)
        if not isinstance(raw_val, list):
            continue
        for item in raw_val:
            if isinstance(item, str):
                cleaned = item.strip().strip("/")
                if _KEBAB_SLUG_RE.fullmatch(cleaned):
                    collected.append(cleaned)
    return collected


def load_vault_config(
    *,
    config_path: Path | None = None,
    repo_root: Path | None = None,
    user_home: Path | None = None,
) -> tuple[VaultConfig, tuple[str, ...]]:
    """Load and layer PARA vault rules from canonical defaults, user_home, repo_root, and explicit config."""
    areas: set[str] = set(REQUIRED_AREA_DIRS)
    resources: set[str] = set(REQUIRED_RESOURCE_DIRS)
    seed_indexes = True
    sources: list[str] = ["builtin:default"]

    candidate_files: list[Path] = []
    if user_home is not None:
        candidate_files.append(user_home / ".nyssa-ai" / "agent-skills" / "config.json")
    if repo_root is not None:
        candidate_files.append(repo_root / ".nyssa-ai" / "agent-skills" / "config.json")
    if config_path is not None:
        candidate_files.append(config_path)

    for candidate in candidate_files:
        if not candidate.is_file():
            continue
        loaded = json.loads(candidate.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            continue
        payload = _extract_para_payload(loaded)
        if payload is None:
            continue
        areas.update(_collect_valid_slugs(payload, "extraRequiredAreas", "extra_required_areas"))
        resources.update(
            _collect_valid_slugs(payload, "extraRequiredResources", "extra_required_resources")
        )
        raw_seed = payload.get("seedIndexes", payload.get("seed_indexes"))
        if isinstance(raw_seed, bool):
            seed_indexes = raw_seed
        sources.append(str(candidate))

    return (
        VaultConfig(
            required_areas=tuple(sorted(areas)),
            required_resources=tuple(sorted(resources)),
            seed_indexes=seed_indexes,
            ignored_dot_dirs=DEFAULT_IGNORED_DOT_DIRS,
        ),
        tuple(sources),
    )


def vault_config(
    *,
    config_path: Path | None = None,
    repo_root: Path | None = None,
    user_home: Path | None = None,
) -> tuple[VaultConfig, tuple[str, ...]]:
    """Primary export matching module filename vault_config.py."""
    return load_vault_config(
        config_path=config_path,
        repo_root=repo_root,
        user_home=user_home,
    )
