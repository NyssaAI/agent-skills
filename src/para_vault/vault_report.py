"""Responsibility: Immutable aggregated report and canonical directory constants for PARA vault validation.
Public interface:
+-- REQUIRED_AREA_DIRS
+-- REQUIRED_RESOURCE_DIRS
+-- REQUIRED_TOP_LEVEL_DIRS
`-- VaultReport
    +-- config_sources
    +-- created_paths
    +-- error_count
    +-- findings
    +-- passed
    +-- vault_root
    `-- warning_count
"""

from __future__ import annotations

from dataclasses import dataclass

from para_vault.vault_finding import VaultFinding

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
