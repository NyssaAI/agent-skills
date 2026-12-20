"""Co-located CLI wrapper for manage-file-operations hash-verified execution and link repair."""

from __future__ import annotations

from pathlib import Path
import sys

for parent in Path(__file__).resolve().parents:
    if (parent / "src" / "file_operations" / "executor.py").is_file():
        if str(parent / "src") not in sys.path:
            sys.path.insert(0, str(parent / "src"))
        break

from file_operations.executor import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
