"""Responsibility: Immutable data structures for writing-voice style lint findings.
Public interface:
`-- LintFinding
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LintFinding:
    """Single deterministic style violation or warning."""

    rule_id: str
    severity: str
    line: int
    column: int
    paragraph: int
    match: str
    message: str
