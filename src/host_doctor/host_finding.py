"""Responsibility: Define immutable host installation health entries and Three-Scope diagnostic reports.
Public interface:
+-- HostDoctorReport
+-- HostHealthEntry
`-- ScopeFinding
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
class ScopeFinding:
    """Storage boundary or Three-Scope isolation diagnostic finding."""

    rule_id: str
    severity: str
    path: str
    message: str
    repair_command: str


@dataclass(frozen=True)
class HostDoctorReport:
    """Aggregated host installation and Three-Scope hygiene diagnostic report."""

    passed: bool
    expected_version: str
    hosts: tuple[HostHealthEntry, ...]
    root_findings: tuple[ScopeFinding, ...]
