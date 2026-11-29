"""Responsibility: Package export surface for deterministic writing-voice style linting and profile resolution.
Public interface:
(none)
"""

from __future__ import annotations

from writing_voice.config import config, load_lint_config, resolve_profile_bundle
from writing_voice.lint_finding import LintFinding
from writing_voice.lint_report import (
    DEFAULT_LINT_RULES_PATH,
    DEFAULT_PROFILE_DIR,
    LintReport,
)
from writing_voice.linter import lint_file, lint_text, linter, report_to_dict

__all__ = [
    "DEFAULT_LINT_RULES_PATH",
    "DEFAULT_PROFILE_DIR",
    "LintFinding",
    "LintReport",
    "config",
    "lint_file",
    "lint_text",
    "linter",
    "load_lint_config",
    "report_to_dict",
    "resolve_profile_bundle",
]
