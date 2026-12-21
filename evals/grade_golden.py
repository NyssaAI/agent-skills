#!/usr/bin/env python3
"""Thin CLI wrapper re-exporting src/eval_harness/golden_grader.py."""

from __future__ import annotations

from pathlib import Path
import sys

_HERE = Path(__file__).resolve()
for _parent_idx in (1, 3):
    if len(_HERE.parents) > _parent_idx:
        _cand = _HERE.parents[_parent_idx] / "src"
        if _cand.is_dir():
            if str(_cand) not in sys.path:
                sys.path.insert(0, str(_cand))
            break

from eval_harness.golden_grader import grade_workspace, main, self_test_fixtures  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
