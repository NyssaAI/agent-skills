"""Responsibility: Define immutable host installation health entries and five-root diagnostic reports.
Public interface:
+-- FiveRootFinding
+-- HostDoctorReport
`-- HostHealthEntry
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HostHealthEntry:
    """Installation and startup-hook health record for one supported AI coding host."""

    host: str
    installed: bool
    installed_version: str | None
    expected_version: str
    hook_delivery: str
    healthy: bool
    repair_steps: tuple[str, ...] = ()


@dataclass(frozen=True)
class FiveRootFinding:
    """Storage boundary or root isolation diagnostic finding."""

    rule_id: str
    severity: str
    path: str
    message: str
    repair_command: str


@dataclass(frozen=True)
class HostDoctorReport:
    """Aggregated host installation and five-root hygiene diagnostic report."""

    passed: bool
    expected_version: str
    hosts: tuple[HostHealthEntry, ...]
    root_findings: tuple[FiveRootFinding, ...]
