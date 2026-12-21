#!/usr/bin/env python3
"""Thin CLI wrapper re-exporting src/eval_harness/waza_*.py."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import sys

_HERE = Path(__file__).resolve()
for _parent_idx in (1, 3):
    if len(_HERE.parents) > _parent_idx:
        _cand = _HERE.parents[_parent_idx] / "src"
        if _cand.is_dir():
            if str(_cand) not in sys.path:
                sys.path.insert(0, str(_cand))
            break

from eval_harness import waza_cli_exec as _waza_cli_exec  # noqa: E402
from eval_harness import waza_config as _waza_config  # noqa: E402
from eval_harness import waza_preflight as _waza_preflight  # noqa: E402
from eval_harness.waza_ast import (  # noqa: E402
    _as_str_list,
    _eval_safe_ast_node,
    _evaluate_safe_assertion,
)
from eval_harness.waza_cli import main  # noqa: E402
from eval_harness.waza_cli_exec import (  # noqa: E402
    run_adversarial_cli_multi_model,
    run_waza_cli_multi_model,
)
from eval_harness.waza_config import (  # noqa: E402
    HOST_AGENT_EXECUTORS,
    ROOT,
    SAFE_SKILL_NAME_RE,
    SUPPORTED_EXECUTORS,
    WAZA_CLI_EXECUTORS,
    WazaResolvedConfig,
    _candidate_sha256_for_repo,
    _dump_yaml_or_json_compatible,
    _load_module,
    _load_yaml_file,
    _normalize_skill_name,
    _require_safe_skill_name,
    _resolve_suite_tasks,
    _resolve_validate_script,
    _safe_slug,
    _suite_sha256,
    resolve_plugin_root,
    resolve_waza_config,
)
from eval_harness.waza_det_grader import _evaluate_deterministic_grader  # noqa: E402
from eval_harness.waza_host_grader import (  # noqa: E402
    _evaluate_expected_assertions,
    grade_host_run,
)
from eval_harness.waza_preflight import _populate_workspace_from_task, preflight  # noqa: E402
from eval_harness.waza_prepare import (  # noqa: E402
    prepare_adversarial_host_run,
    prepare_host_run,
)

if __name__ == "__main__":
    raise SystemExit(main())
