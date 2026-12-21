"""Responsibility: Immutable aggregated report and canonical directory constants for PARA vault validation.
Public interface:
`-- VaultReport
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from manage_vault.vault_finding import VaultFinding

REQUIRED_TOP_LEVEL_DIRS: tuple[str, ...] = (
    "0-inbox",
    "1-projects",
    "2-areas",
    "3-resources",
    "4-archives",
)

REQUIRED_AREA_DIRS: tuple[str, ...] = (
    "calendar",
    "daily-plans",
    "decisions",
    "email",
    "meetings",
)

REQUIRED_RESOURCE_DIRS: tuple[str, ...] = (
    "glossary",
    "goals",
    "organization",
    "people",
    "rules",
    "templates",
)


@dataclass(frozen=True)
class VaultReport:
    """Aggregated validation or initialization report for a PARA vault."""

    vault_root: str
    passed: bool
    error_count: int
    warning_count: int
    findings: tuple[VaultFinding, ...] = ()
    created_paths: tuple[str, ...] = ()
    config_sources: tuple[str, ...] = ()
    migration_diffs: Mapping[str, str] = field(default_factory=dict)
