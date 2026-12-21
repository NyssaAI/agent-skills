"""Responsibility: Validate PARA vault Markdown frontmatter roles (RecordKind state vs Document Maturity) and emit read-only migration diffs.
Public interface:
+-- BLOCKER_STATES
+-- RECORD_KINDS
+-- VALID_DOCUMENT_MATURITY
+-- WORK_STATES
+-- check_vault_frontmatter(vault_root, findings)
`-- parse_markdown_frontmatter(text)
"""

from __future__ import annotations

import difflib
import os
from pathlib import Path
import re

from manage_vault.vault_finding import VaultFinding
from manage_vault.vault_report import REQUIRED_TOP_LEVEL_DIRS

RECORD_KINDS = frozenset({"project", "milestone", "task", "blocker", "daily-plan"})
WORK_STATES = frozenset({"not-started", "in-progress", "completed", "cancelled"})
BLOCKER_STATES = frozenset({"open", "resolved"})
VALID_DOCUMENT_MATURITY = frozenset({"raw", "draft", "reviewed", "established"})
RETIRED_STATE_KEYS: dict[str, str] = {
    "task-state": "state",
    "project-state": "state",
    "milestone-state": "state",
    "blocker-state": "state",
    "template-maturity": "document-maturity",
}
RETIRED_MATURITY_VALUES: dict[str, str] = {
    "developing": "draft",
    "refining": "reviewed",
    "current": "established",
}
_FM_BLOCK_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.S)
_DOD_HEADING_RE = re.compile(r"^##\s+Definition of Done\b", re.M)


def parse_markdown_frontmatter(text: str) -> tuple[dict[str, str] | None, str]:
    """Parse flat YAML key-value frontmatter from Markdown text."""
    match = _FM_BLOCK_RE.match(text)
    if not match:
        return None, text
    fields: dict[str, str] = {}
    for raw_line in match.group(1).splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        k, v = stripped.split(":", 1)
        fields[k.strip()] = v.strip().strip("\"'")
    return fields, text[match.end() :]


def _build_migrated_text(original: str) -> str:
    match = _FM_BLOCK_RE.match(original)
    if not match:
        return original
    fm_lines = match.group(1).splitlines()
    new_lines: list[str] = []
    for line in fm_lines:
        if ":" not in line:
            new_lines.append(line)
            continue
        key_part, val_part = line.split(":", 1)
        clean_key = key_part.strip()
        clean_val = val_part.strip().strip("\"'")
        replacement_key = RETIRED_STATE_KEYS.get(clean_key, clean_key)
        replacement_val = (
            RETIRED_MATURITY_VALUES.get(clean_val, val_part.strip())
            if replacement_key == "document-maturity"
            else val_part.strip()
        )
        new_lines.append(f"{replacement_key}: {replacement_val}")
    rebuilt_fm = "---\n" + "\n".join(new_lines) + "\n---\n"
    return rebuilt_fm + original[match.end() :]


def check_vault_frontmatter(
    vault_root: Path,
    findings: list[VaultFinding],
    *,
    migrate_dry_run: bool = False,
    top_dirs: tuple[str, ...] | None = None,
    inbox_rel: str = "0-inbox",
    daily_plans_rel: str = "2-areas/daily-plans",
) -> dict[str, str]:
    """Audit frontmatter across vault Markdown documents without mutating files on disk."""
    resolved_root = vault_root.resolve()
    migration_diffs: dict[str, str] = {}
    scan_dirs = top_dirs if top_dirs is not None else REQUIRED_TOP_LEVEL_DIRS
    inbox_top = Path(inbox_rel).parts[0] if inbox_rel else ""
    dp_norm = daily_plans_rel.strip("/")

    for top_dir in scan_dirs:
        if inbox_top and top_dir == inbox_top:
            continue
        top_path = resolved_root / top_dir
        if not top_path.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(top_path):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            for fname in sorted(filenames):
                if fname.startswith(".") or not fname.lower().endswith(".md"):
                    continue
                md_path = Path(dirpath) / fname
                rel_posix = md_path.relative_to(resolved_root).as_posix()
                raw_text = md_path.read_text(encoding="utf-8", errors="ignore")
                fm, body = parse_markdown_frontmatter(raw_text)
                if fm is None:
                    continue

                needs_diff = False
                for retired_key, target_key in RETIRED_STATE_KEYS.items():
                    if retired_key in fm:
                        needs_diff = True
                        findings.append(
                            VaultFinding(
                                "PARA-FM-RETIRED-KEY",
                                "error",
                                rel_posix,
                                f"Retired frontmatter key '{retired_key}' detected; replace with '{target_key}'.",
                                f"Rename '{retired_key}:' to '{target_key}:'.",
                            )
                        )

                rec_type = fm.get("type", "").strip().lower()
                if rec_type in RECORD_KINDS:
                    state_val = fm.get("state", "").strip().lower()
                    if rec_type in {"project", "milestone", "task"} and "state" in fm and state_val not in WORK_STATES:
                        findings.append(
                            VaultFinding(
                                "PARA-FM-STATE",
                                "error",
                                rel_posix,
                                f"Invalid state '{state_val}' for RecordKind '{rec_type}'.",
                                f"Use one of: {', '.join(sorted(WORK_STATES))}.",
                            )
                        )
                    elif rec_type in {"project", "milestone", "task"} and "state" not in fm and not needs_diff:
                        findings.append(
                            VaultFinding(
                                "PARA-FM-STATE",
                                "error",
                                rel_posix,
                                f"Missing required 'state' field on RecordKind '{rec_type}'.",
                                "Add 'state: not-started | in-progress | completed | cancelled'.",
                            )
                        )
                    elif rec_type == "blocker" and state_val not in BLOCKER_STATES and not needs_diff:
                        findings.append(
                            VaultFinding(
                                "PARA-FM-STATE",
                                "error",
                                rel_posix,
                                f"Invalid or missing blocker state '{state_val}'.",
                                "Use 'state: open' or 'state: resolved'.",
                            )
                        )
                    if rec_type in {"task", "milestone"} and not _DOD_HEADING_RE.search(body):
                        findings.append(
                            VaultFinding(
                                "PARA-FM-DOD",
                                "error",
                                rel_posix,
                                f"RecordKind '{rec_type}' requires an embedded '## Definition of Done' section.",
                                "Add '## Definition of Done' with checklist items.",
                            )
                        )
                elif not (dp_norm and (rel_posix == dp_norm or rel_posix.startswith(f"{dp_norm}/"))):
                    mat = fm.get("document-maturity", "").strip().lower()
                    if mat and mat not in VALID_DOCUMENT_MATURITY:
                        if mat in RETIRED_MATURITY_VALUES:
                            needs_diff = True
                        findings.append(
                            VaultFinding(
                                "PARA-FM-MATURITY",
                                "error",
                                rel_posix,
                                f"Invalid document-maturity '{mat}'.",
                                f"Use one of: {', '.join(sorted(VALID_DOCUMENT_MATURITY))}.",
                            )
                        )

                if migrate_dry_run and needs_diff:
                    migrated = _build_migrated_text(raw_text)
                    if migrated != raw_text:
                        diff_lines = difflib.unified_diff(
                            raw_text.splitlines(keepends=True),
                            migrated.splitlines(keepends=True),
                            fromfile=f"a/{rel_posix}",
                            tofile=f"b/{rel_posix}",
                        )
                        migration_diffs[rel_posix] = "".join(diff_lines)

    return migration_diffs
