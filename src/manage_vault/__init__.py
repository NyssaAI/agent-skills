"""Responsibility: Package export surface for deterministic PARA vault validation and initialization.
Public interface:
(none)
"""

from __future__ import annotations

from manage_vault.glossary_rules import check_glossary_structure, glossary_rules
from manage_vault.validator import (
    init_vault,
    main,
    report_to_dict,
    validate_vault,
    validator,
)
from manage_vault.vault_config import (
    DEFAULT_IGNORED_DOT_DIRS,
    VaultConfig,
    load_vault_config,
    vault_config,
)
from manage_vault.vault_finding import VaultFinding
from manage_vault.vault_report import (
    REQUIRED_AREA_DIRS,
    REQUIRED_RESOURCE_DIRS,
    REQUIRED_TOP_LEVEL_DIRS,
    VaultReport,
)

__all__ = [
    "DEFAULT_IGNORED_DOT_DIRS",
    "REQUIRED_AREA_DIRS",
    "REQUIRED_RESOURCE_DIRS",
    "REQUIRED_TOP_LEVEL_DIRS",
    "VaultConfig",
    "VaultFinding",
    "VaultReport",
    "check_glossary_structure",
    "glossary_rules",
    "init_vault",
    "load_vault_config",
    "main",
    "report_to_dict",
    "validate_vault",
    "validator",
    "vault_config",
]
