"""Responsibility: Immutable data structure for PARA vault structure and naming findings.
Public interface:
`-- VaultFinding
    +-- message
    +-- path
    +-- rule_id
    +-- severity
    `-- suggestion
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VaultFinding:
    """Single deterministic PARA vault structure or naming finding."""

    rule_id: str
    severity: str
    path: str
    message: str
    suggestion: str = ""
