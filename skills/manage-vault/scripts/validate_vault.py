"""CLI wrapper for skills/manage-vault/scripts/validate_vault.py forwarding to manage_vault.validator."""

from __future__ import annotations

from pathlib import Path
import sys

HERE = Path(__file__).resolve()
for parent in HERE.parents:
    if (parent / "src" / "manage_vault" / "validator.py").is_file():
        if str(parent / "src") not in sys.path:
            sys.path.insert(0, str(parent / "src"))
        break

from manage_vault.validator import (  # noqa: E402
    init_vault,
    main,
    report_to_dict,
    validate_vault,
)
from manage_vault.vault_config import VaultConfig, load_vault_config  # noqa: E402
from manage_vault.vault_finding import VaultFinding  # noqa: E402
from manage_vault.vault_report import (  # noqa: E402
    REQUIRED_AREA_DIRS,
    REQUIRED_RESOURCE_DIRS,
    REQUIRED_TOP_LEVEL_DIRS,
    VaultReport,
)

__all__ = [
    "REQUIRED_AREA_DIRS",
    "REQUIRED_RESOURCE_DIRS",
    "REQUIRED_TOP_LEVEL_DIRS",
    "VaultConfig",
    "VaultFinding",
    "VaultReport",
    "init_vault",
    "load_vault_config",
    "main",
    "report_to_dict",
    "validate_vault",
]


if __name__ == "__main__":
    raise SystemExit(main())
