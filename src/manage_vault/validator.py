"""Responsibility: Deterministic PARA vault structure validator, scaffolder, frontmatter/link auditor, and CLI.
Public interface:
+-- init_vault(vault_root)
+-- main(argv)
+-- report_to_dict(report)
+-- validate_vault(vault_root)
`-- validator(argv)
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import datetime as dt
import json
import os
from pathlib import Path
import sys

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from manage_vault.frontmatter_rules import check_vault_frontmatter  # noqa: E402
from manage_vault.glossary_rules import check_glossary_structure  # noqa: E402
from manage_vault.link_rules import check_vault_links  # noqa: E402
from manage_vault.naming_rules import (  # noqa: E402
    check_area_directory,
    check_area_file,
    check_people_and_org_structure,
    check_resource_file,
    is_valid_dir_name,
    is_valid_md_stem,
)
from manage_vault.schema_validator import init_schema_vault, validate_schema_vault  # noqa: E402
from manage_vault.vault_cli import run_validator_cli  # noqa: E402
from manage_vault.vault_config import VaultConfig, load_vault_config  # noqa: E402
from manage_vault.vault_finding import VaultFinding  # noqa: E402
from manage_vault.vault_report import (  # noqa: E402
    REQUIRED_AREA_DIRS,
    REQUIRED_RESOURCE_DIRS,
    REQUIRED_TOP_LEVEL_DIRS,
    VaultReport,
)
from manage_vault.vault_schema import (  # noqa: E402
    VaultLayout,
    load_preset_layout,
    resolve_role_path,
)

__all__ = [
    "REQUIRED_AREA_DIRS", "REQUIRED_RESOURCE_DIRS", "REQUIRED_TOP_LEVEL_DIRS",
    "VaultConfig", "VaultFinding", "VaultReport",
    "init_vault", "load_vault_config", "main", "report_to_dict", "validate_vault", "validator",
]


def report_to_dict(report: VaultReport) -> dict[str, object]:
    """Serialize a frozen VaultReport into a JSON-compatible dictionary."""
    return {
        "vault_root": report.vault_root,
        "passed": report.passed,
        "error_count": report.error_count,
        "warning_count": report.warning_count,
        "created_paths": list(report.created_paths),
        "config_sources": list(report.config_sources),
        "findings": [asdict(item) for item in report.findings],
        "migration_diffs": dict(report.migration_diffs),
    }


def _add(findings: list[VaultFinding], rule_id: str, severity: str, rel_path: str, message: str, suggestion: str = "") -> None:
    findings.append(VaultFinding(rule_id, severity, rel_path, message, suggestion))


def validate_vault(
    vault_root: Path,
    *,
    config: VaultConfig | None = None,
    config_sources: tuple[str, ...] = (),
    fail_on_warnings: bool = False,
    check_frontmatter: bool = False,
    check_links: bool = False,
    migrate_dry_run: bool = False,
    layout: VaultLayout | None = None,
    preset: str | None = None,
) -> VaultReport:
    """Validate a vault_root against its active VaultLayout (PARA, Standard, or Custom)."""
    active = config or VaultConfig()
    resolved_root = vault_root.resolve()
    findings: list[VaultFinding] = []
    active_layout = layout or (load_preset_layout(preset) if preset else None)

    if not resolved_root.is_dir():
        _add(findings, "vault-root-missing", "error", ".",
             f"Vault root does not exist or is not a directory: {resolved_root}",
             "Pass an existing vault_root or run 'init <vault_root>'.")
        return VaultReport(str(resolved_root), False, 1, 0, tuple(findings), (), config_sources)

    if (resolved_root / ".nyssa-ai").exists():
        _add(findings, "forbidden-nyssa-config", "error", ".nyssa-ai",
             "vault_root must never contain '.nyssa-ai/' configuration or runtime state.")
    if active_layout is not None and active_layout.preset != "para":
        validate_schema_vault(resolved_root, active_layout, findings, active.ignored_dot_dirs)
        findings.sort(key=lambda item: (item.path, 0 if item.severity == "error" else 1, item.rule_id))
        err_cnt = sum(1 for item in findings if item.severity == "error")
        warn_cnt = sum(1 for item in findings if item.severity == "warning")
        ok_flag = err_cnt == 0 and (not fail_on_warnings or warn_cnt == 0)
        return VaultReport(
            vault_root=str(resolved_root), passed=ok_flag, error_count=err_cnt,
            warning_count=warn_cnt, findings=tuple(findings), config_sources=config_sources,
        )
    if (resolved_root / "0-inbox" / "archive").exists():
        _add(findings, "forbidden-inbox-archive", "error", "0-inbox/archive",
             "Forbidden '0-inbox/archive/' folder detected.")

    for top_dir in REQUIRED_TOP_LEVEL_DIRS:
        if not (resolved_root / top_dir).is_dir():
            _add(findings, "missing-top-level-dir", "error", top_dir,
                 f"Missing mandatory top-level PARA directory '{top_dir}/'.")

    areas_root = resolved_root / "2-areas"
    if areas_root.is_dir():
        for area in active.required_areas:
            if not (areas_root / area).is_dir():
                _add(findings, "missing-required-area", "error", f"2-areas/{area}",
                     f"Missing mandatory Area directory '2-areas/{area}/'.")

    resources_root = resolved_root / "3-resources"
    if resources_root.is_dir():
        for resource in active.required_resources:
            if not (resources_root / resource).is_dir():
                _add(findings, "missing-required-resource", "error", f"3-resources/{resource}",
                     f"Missing mandatory Resource directory '3-resources/{resource}/'.")

    for top_dir in REQUIRED_TOP_LEVEL_DIRS:
        top_path = resolved_root / top_dir
        if not top_path.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(top_path):
            rel_current = Path(dirpath).relative_to(resolved_root)
            next_dirs: list[str] = []
            for dname in sorted(dirnames):
                if dname == ".nyssa-ai":
                    _add(findings, "forbidden-nyssa-config", "error", (rel_current / dname).as_posix(),
                         "vault_root must never contain '.nyssa-ai/' configuration or runtime state.")
                    continue
                if dname.startswith(".") or dname in active.ignored_dot_dirs:
                    continue
                next_dirs.append(dname)
                rel_child = rel_current / dname
                if top_dir == "2-areas" and len(rel_child.parts) >= 3:
                    check_area_directory(rel_child, dname, findings)
                elif not is_valid_dir_name(dname):
                    _add(findings, "non-kebab-case-dir", "error", rel_child.as_posix(),
                         f"Directory '{dname}' must be lowercase kebab-case.")
            dirnames[:] = next_dirs

            for fname in sorted(filenames):
                if fname.startswith("."):
                    continue
                rel_file = rel_current / fname
                if top_dir == "2-areas" and len(rel_file.parts) >= 3:
                    check_area_file(rel_file, fname, findings)
                elif top_dir == "3-resources" and len(rel_file.parts) >= 3:
                    check_resource_file(rel_file, fname, findings)
                elif "attachments" not in rel_file.parts[1:-1]:
                    if fname.lower().endswith(".md") and not is_valid_md_stem(Path(fname).stem):
                        _add(findings, "non-kebab-case-name", "error", rel_file.as_posix(),
                             f"Markdown filename '{fname}' must use lowercase kebab-case.")

    check_people_and_org_structure(resolved_root, findings)
    check_glossary_structure(resolved_root, findings)

    migration_diffs: dict[str, str] = {}
    if check_frontmatter or migrate_dry_run:
        migration_diffs = check_vault_frontmatter(resolved_root, findings, migrate_dry_run=migrate_dry_run)
    if check_links:
        check_vault_links(resolved_root, findings)

    findings.sort(key=lambda item: (item.path, 0 if item.severity == "error" else 1, item.rule_id))
    error_count = sum(1 for item in findings if item.severity == "error")
    warning_count = sum(1 for item in findings if item.severity == "warning")
    passed = error_count == 0 and (not fail_on_warnings or warning_count == 0)
    return VaultReport(
        vault_root=str(resolved_root), passed=passed, error_count=error_count,
        warning_count=warning_count, findings=tuple(findings),
        config_sources=config_sources, migration_diffs=migration_diffs,
    )


def _starter_index_content(title: str, intro: str, created_date: str) -> str:
    return (
        "---\n"
        "type: moc\n"
        f"created: {created_date}\n"
        "document-maturity: draft\n"
        "tags: []\n"
        "---\n\n"
        f"# {title}\n\n"
        f"{intro}\n"
    )


def init_vault(
    vault_root: Path,
    *,
    config: VaultConfig | None = None,
    config_sources: tuple[str, ...] = (),
    seed_indexes: bool | None = None,
    today: str | None = None,
    layout: VaultLayout | None = None,
    preset: str | None = None,
) -> VaultReport:
    """Non-destructively create missing vault directories and optional starter indexes."""
    active = config or VaultConfig()
    should_seed = active.seed_indexes if seed_indexes is None else seed_indexes
    created_date = today or dt.date.today().isoformat()
    resolved_root = vault_root.resolve()
    active_layout = layout or (load_preset_layout(preset) if preset else None)
    if active_layout is not None and active_layout.preset != "para":
        created_schema = init_schema_vault(resolved_root, active_layout, today=created_date)
        validated_s = validate_vault(resolved_root, config=active, config_sources=config_sources, layout=active_layout)
        return VaultReport(
            vault_root=validated_s.vault_root, passed=validated_s.passed, error_count=validated_s.error_count,
            warning_count=validated_s.warning_count, findings=validated_s.findings,
            created_paths=tuple(created_schema), config_sources=validated_s.config_sources,
        )
    created: list[str] = []

    if not resolved_root.exists():
        resolved_root.mkdir(parents=True, exist_ok=True)
        created.append(".")

    for top_dir in REQUIRED_TOP_LEVEL_DIRS:
        target = resolved_root / top_dir
        if not target.exists():
            target.mkdir(parents=True, exist_ok=True)
            created.append(f"{top_dir}/")

    for area in active.required_areas:
        target = resolved_root / "2-areas" / area
        if not target.exists():
            target.mkdir(parents=True, exist_ok=True)
            created.append(f"2-areas/{area}/")

    for resource in active.required_resources:
        target = resolved_root / "3-resources" / resource
        if not target.exists():
            target.mkdir(parents=True, exist_ok=True)
            created.append(f"3-resources/{resource}/")

    glossary_md = resolved_root / "3-resources" / "glossary" / "glossary.md"
    if not glossary_md.exists():
        glossary_md.write_text(
            "---\n"
            "type: moc\n"
            f"created: {created_date}\n"
            "document-maturity: draft\n"
            "tags: [glossary]\n"
            "---\n\n"
            "# Business Glossary\n\n"
            "Authoritative business terminology for this vault. Add brief terms directly below or create atomic `<term-slug>.md` notes in `3-resources/glossary/`.\n\n"
            "| Term | Aliases | Avoid / Retired | Context | Definition |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n",
            encoding="utf-8",
        )
        created.append("3-resources/glossary/glossary.md")

    if should_seed:
        starter_files = (
            (
                "3-resources/people/00-people-index.md",
                "People Index",
                "Directory of people dossiers (`<first-last>.md` + optional `<first-last>/` supporting folder).",
            ),
            (
                "3-resources/organization/00-organization-index.md",
                "Organization Index",
                "Top-level organization hierarchy linking unit indexes (`<unit>/00-<unit>-index.md`) to people in `3-resources/people/`.",
            ),
        )
        for rel_path, title, intro in starter_files:
            file_path = resolved_root / rel_path
            if not file_path.exists():
                file_path.write_text(_starter_index_content(title, intro, created_date), encoding="utf-8")
                created.append(rel_path)

    validated = validate_vault(resolved_root, config=active, config_sources=config_sources)
    return VaultReport(
        vault_root=validated.vault_root, passed=validated.passed, error_count=validated.error_count,
        warning_count=validated.warning_count, findings=validated.findings,
        created_paths=tuple(created), config_sources=validated.config_sources,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for validate, init, and workflow commands."""
    return run_validator_cli(argv)


def validator(argv: list[str] | None = None) -> int:
    """Primary export matching module filename validator.py."""
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
