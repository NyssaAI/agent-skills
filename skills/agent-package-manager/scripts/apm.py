"""CLI wrapper for skills/agent-package-manager/scripts/apm.py forwarding to package_manager.apm_tui."""

from __future__ import annotations

from pathlib import Path
import sys

HERE = Path(__file__).resolve()
for parent in HERE.parents:
    if (parent / "src" / "package_manager" / "apm_tui.py").is_file():
        if str(parent / "src") not in sys.path:
            sys.path.insert(0, str(parent / "src"))
        break

from package_manager.apm_tui import build_apm_viewmodel, main  # noqa: E402

__all__ = ["build_apm_viewmodel", "main"]


if __name__ == "__main__":
    raise SystemExit(main())
