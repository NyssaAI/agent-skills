"""CLI wrapper for skills/write-like-me/scripts/lint_style.py forwarding to writing_voice.linter."""

from __future__ import annotations

from pathlib import Path
import sys

HERE = Path(__file__).resolve()
for parent in HERE.parents:
    if (parent / "src" / "writing_voice" / "linter.py").is_file():
        if str(parent / "src") not in sys.path:
            sys.path.insert(0, str(parent / "src"))
        break

from writing_voice.config import load_lint_config, resolve_profile_bundle  # noqa: E402
from writing_voice.lint_finding import LintFinding  # noqa: E402
from writing_voice.lint_report import (  # noqa: E402
    DEFAULT_LINT_RULES_PATH,
    DEFAULT_PROFILE_DIR,
    LintReport,
)
from writing_voice.linter import lint_file, lint_text, main, report_to_dict  # noqa: E402

__all__ = [
    "DEFAULT_LINT_RULES_PATH",
    "DEFAULT_PROFILE_DIR",
    "LintFinding",
    "LintReport",
    "lint_file",
    "lint_text",
    "load_lint_config",
    "main",
    "report_to_dict",
    "resolve_profile_bundle",
]


if __name__ == "__main__":
    raise SystemExit(main())
