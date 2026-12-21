"""Responsibility: Schema-driven validation and scaffolding for non-PARA ('standard' or 'custom') spanning-tree vault layouts.
Public interface:
+-- init_schema_vault(vault_root, layout, today)
`-- validate_schema_vault(vault_root, layout, findings, ignored_dot_dirs)
"""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

from manage_vault.glossary_rules import check_glossary_structure
from manage_vault.naming_rules import is_valid_dir_name
from manage_vault.vault_finding import VaultFinding
from manage_vault.vault_schema import (
    VaultLayout,
    resolve_node_path,
    resolve_role_path,
    validate_spanning_tree,
)


def _add(
    findings: list[VaultFinding],
    rule_id: str,
    severity: str,
    rel_path: str,
    message: str,
    suggestion: str = "",
) -> None:
    findings.append(VaultFinding(rule_id, severity, rel_path, message, suggestion))


def validate_schema_vault(
    resolved_root: Path,
    layout: VaultLayout,
    findings: list[VaultFinding],
    ignored_dot_dirs: frozenset[str],
) -> None:
    """Validate a standard or custom VaultLayout spanning tree, universal kebab-case warnings, and glossary."""
    for tree_err in validate_spanning_tree(layout):
        _add(findings, "invalid-vault-schema", "error", ".", tree_err)

    inbox_rel = resolve_role_path(layout, "inbox")
    if inbox_rel and (resolved_root / inbox_rel / "archive").exists():
        _add(
            findings,
            "forbidden-inbox-archive",
            "error",
            f"{inbox_rel}/archive",
            f"Forbidden '{inbox_rel}/archive/' folder detected.",
        )

    for node in layout.folders:
        if node.node_kind != "static" or not node.required:
            continue
        rel = resolve_node_path(layout, node.id)
        if rel and not (resolved_root / rel).is_dir():
            _add(
                findings,
                "missing-required-dir",
                "error",
                rel,
                f"Missing required folder '{rel}/' declared in '{layout.preset}' vault schema.",
                f"Run 'validate_vault.py init {resolved_root} --preset {layout.preset}'.",
            )

    for dirpath, dirnames, _ in os.walk(resolved_root):
        rel_cur = Path(dirpath).relative_to(resolved_root)
        next_dirs: list[str] = []
        for dname in sorted(dirnames):
            if dname == ".nyssa-ai":
                rel_bad = (rel_cur / dname).as_posix() if rel_cur != Path(".") else dname
                _add(
                    findings,
                    "forbidden-nyssa-config",
                    "error",
                    rel_bad,
                    "vault_root must never contain '.nyssa-ai/' configuration or runtime state.",
                )
                continue
            if dname.startswith(".") or dname in ignored_dot_dirs:
                continue
            next_dirs.append(dname)
            rel_child = (rel_cur / dname).as_posix() if rel_cur != Path(".") else dname
            if not is_valid_dir_name(dname):
                sev = "error" if layout.conventions.non_kebab_diagnostic == "error" else "warning"
                _add(
                    findings,
                    "VAULT-FOLDER-CASE",
                    sev,
                    rel_child,
                    f"Folder '{dname}' does not use lowercase kebab-case.",
                    f"Run 'validate_vault.py fix-case {resolved_root} --apply' for link-safe kebab-case renames.",
                )
        dirnames[:] = next_dirs

    glossary_rel = resolve_role_path(layout, "glossary")
    if glossary_rel:
        check_glossary_structure(resolved_root, findings, glossary_rel=glossary_rel)


def init_schema_vault(
    resolved_root: Path,
    layout: VaultLayout,
    *,
    today: str | None = None,
) -> list[str]:
    """Non-destructively scaffold required static folders and Ubiquitous Language glossary for a VaultLayout."""
    created_date = today or dt.date.today().isoformat()
    created: list[str] = []
    if not resolved_root.exists():
        resolved_root.mkdir(parents=True, exist_ok=True)
        created.append(".")

    for node in layout.folders:
        if node.node_kind != "static" or not node.required:
            continue
        rel = resolve_node_path(layout, node.id)
        if not rel:
            continue
        target = resolved_root / rel
        if not target.exists():
            target.mkdir(parents=True, exist_ok=True)
            created.append(f"{rel}/")

    glossary_rel = resolve_role_path(layout, "glossary")
    if glossary_rel:
        glossary_md = resolved_root / glossary_rel / "glossary.md"
        glossary_md.parent.mkdir(parents=True, exist_ok=True)
        if not glossary_md.exists():
            glossary_md.write_text(
                "---\n"
                "type: moc\n"
                f"created: {created_date}\n"
                "document-maturity: draft\n"
                "tags: [glossary]\n"
                "---\n\n"
                "# Ubiquitous Language Glossary\n\n"
                f"Authoritative terminology for this vault. Add brief terms below or create atomic `<term-slug>.md` notes in `{glossary_rel}/`.\n\n"
                "| Term | Aliases | Avoid / Retired | Context | Definition |\n"
                "| :--- | :--- | :--- | :--- | :--- |\n",
                encoding="utf-8",
            )
            created.append(f"{glossary_rel}/glossary.md")
    return created
