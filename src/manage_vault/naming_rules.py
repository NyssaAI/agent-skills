"""Responsibility: Deterministic directory and filename rules for PARA vault Areas, Resources, and naming checks.
Public interface:
+-- check_area_directory(rel_dir, dir_name, findings)
+-- check_area_file(rel_file, filename, findings)
+-- check_people_and_org_structure(vault_root, findings)
+-- check_resource_file(rel_file, filename, findings)
+-- is_valid_dir_name(name)
+-- is_valid_md_stem(stem)
`-- naming_rules()
"""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
import re

from manage_vault.vault_finding import VaultFinding

_KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_YMD_RE = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})$")
_WE_YMD_RE = re.compile(r"^we-(\d{4})\.(\d{2})\.(\d{2})$")
_YMD_SLUG_RE = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)$")
_WE_YMD_SLUG_RE = re.compile(r"^we-(\d{4})\.(\d{2})\.(\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)$")
_DAILY_PLAN_RE = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})-daily-plan\.md$")
_EMAIL_SUMMARY_RE = re.compile(
    r"^(\d{4})\.(\d{2})\.(\d{2})(?:-([a-z0-9]+(?:-[a-z0-9]+)*))?-email-summary\.md$"
)
_EMAIL_THREAD_RE = re.compile(
    r"^(\d{4})\.(\d{2})\.(\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)-thread\.md$"
)
_CALENDAR_SUMMARY_RE = re.compile(
    r"^we-(\d{4})\.(\d{2})\.(\d{2})(?:-([a-z0-9]+(?:-[a-z0-9]+)*))?-calendar-summary\.md$"
)
_CALENDAR_EVENT_RE = re.compile(
    r"^(\d{4})\.(\d{2})\.(\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)-event\.md$"
)
_DECISION_FILE_RE = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
_GOALS_FILE_RE = re.compile(r"^(\d{4})(?:-q([1-4]))?-goals\.md$")
_TRANSCRIPT_FILE_RE = re.compile(r".*-transcript\.[^.]+$", re.I)


def _parse_valid_date(year: str, month: str, day: str) -> dt.date | None:
    try:
        return dt.date(int(year), int(month), int(day))
    except ValueError:
        return None


def _add(
    findings: list[VaultFinding],
    rule_id: str,
    severity: str,
    rel_path: str,
    message: str,
    suggestion: str = "",
) -> None:
    findings.append(VaultFinding(rule_id, severity, rel_path, message, suggestion))


def is_valid_dir_name(name: str) -> bool:
    """Return True if a directory name is lowercase kebab-case or a valid date-prefixed slug."""
    if _KEBAB_RE.fullmatch(name):
        return True
    ymd = _YMD_RE.fullmatch(name)
    if ymd is not None:
        return _parse_valid_date(*ymd.groups()) is not None
    we = _WE_YMD_RE.fullmatch(name)
    if we is not None:
        return _parse_valid_date(*we.groups()) is not None
    ymd_slug = _YMD_SLUG_RE.fullmatch(name)
    if ymd_slug is not None:
        return _parse_valid_date(ymd_slug.group(1), ymd_slug.group(2), ymd_slug.group(3)) is not None
    return False


def is_valid_md_stem(stem: str) -> bool:
    """Return True if a Markdown filename stem is lowercase kebab-case or a valid date-prefixed slug."""
    if _KEBAB_RE.fullmatch(stem):
        return True
    ymd_slug = _YMD_SLUG_RE.fullmatch(stem)
    if ymd_slug is not None:
        return _parse_valid_date(ymd_slug.group(1), ymd_slug.group(2), ymd_slug.group(3)) is not None
    we_slug = _WE_YMD_SLUG_RE.fullmatch(stem)
    if we_slug is not None:
        return _parse_valid_date(we_slug.group(1), we_slug.group(2), we_slug.group(3)) is not None
    return False


def _is_valid_template_filename(filename: str) -> bool:
    path = Path(filename)
    return bool(path.stem and path.suffix and path.suffix == path.suffix.lower() and _KEBAB_RE.fullmatch(path.stem))


def check_area_directory(rel_dir: Path, dir_name: str, findings: list[VaultFinding]) -> None:
    """Validate directory naming rules inside 2-areas/."""
    parts = rel_dir.parts
    rel_str = rel_dir.as_posix()
    area = parts[1]

    if area == "daily-plans":
        _add(findings, "invalid-daily-plans-subdir", "error", rel_str,
             f"Unexpected subdirectory '{dir_name}' under 2-areas/daily-plans/.",
             "Keep daily plans flat as 2-areas/daily-plans/YYYY.MM.DD-daily-plan.md.")
        return
    if area == "meetings" and len(parts) == 3:
        m = _YMD_SLUG_RE.fullmatch(dir_name)
        if m is None or _parse_valid_date(m.group(1), m.group(2), m.group(3)) is None:
            _add(findings, "invalid-meeting-folder", "error", rel_str,
                 f"Meeting folder '{dir_name}' must match YYYY.MM.DD-<slug>.",
                 "Rename to YYYY.MM.DD-<slug>/.")
        return
    if area == "email":
        if len(parts) == 3:
            m = _YMD_RE.fullmatch(dir_name)
            if m is None or _parse_valid_date(*m.groups()) is None:
                _add(findings, "invalid-email-folder", "error", rel_str,
                     f"Email folder '{dir_name}' must match YYYY.MM.DD.", "Rename to YYYY.MM.DD/.")
            return
        if len(parts) == 4 and dir_name != "attachments":
            _add(findings, "invalid-email-subfolder", "error", rel_str,
                 f"Only 'attachments/' is allowed inside an email day folder (found '{dir_name}').")
            return
    if area == "calendar":
        if len(parts) == 3:
            m = _WE_YMD_RE.fullmatch(dir_name)
            parsed = _parse_valid_date(*m.groups()) if m is not None else None
            if m is None or parsed is None:
                _add(findings, "invalid-calendar-folder", "error", rel_str,
                     f"Calendar folder '{dir_name}' must match we-YYYY.MM.DD.",
                     "Rename to we-YYYY.MM.DD/ (Sunday ending the Mon-Sun week).")
            elif parsed.weekday() != 6:
                _add(findings, "calendar-week-ending-not-sunday", "warning", rel_str,
                     f"Calendar week-ending folder '{dir_name}' ({parsed.strftime('%A')}) is not a Sunday.")
            return
        if len(parts) == 4 and dir_name != "attachments":
            _add(findings, "invalid-calendar-subfolder", "error", rel_str,
                 f"Only 'attachments/' is allowed inside a calendar week folder (found '{dir_name}').")
            return
    if not is_valid_dir_name(dir_name):
        _add(findings, "non-kebab-case-dir", "error", rel_str,
             f"Directory '{dir_name}' must be lowercase kebab-case.")


def check_area_file(rel_file: Path, filename: str, findings: list[VaultFinding]) -> None:
    """Validate file naming rules inside 2-areas/."""
    parts = rel_file.parts
    rel_str = rel_file.as_posix()
    area = parts[1]
    is_md = filename.lower().endswith(".md")
    if "attachments" in parts[2:-1]:
        return

    if area == "daily-plans":
        if is_md and filename != "00-daily-plans-index.md":
            m = _DAILY_PLAN_RE.fullmatch(filename)
            if m is None or _parse_valid_date(*m.groups()) is None:
                _add(findings, "invalid-daily-plan-name", "error", rel_str,
                     f"Daily plan '{filename}' must match YYYY.MM.DD-daily-plan.md.")
        return

    if area == "decisions":
        if is_md and filename != "00-decisions-index.md":
            m = _DECISION_FILE_RE.fullmatch(filename)
            if m is None or _parse_valid_date(m.group(1), m.group(2), m.group(3)) is None:
                _add(findings, "invalid-decision-name", "error", rel_str,
                     f"Decision note '{filename}' must match YYYY.MM.DD-<decision-slug>.md.")
        return

    if area == "meetings":
        if len(parts) == 3:
            if is_md and filename != "00-meetings-index.md":
                _add(findings, "invalid-meeting-location", "error", rel_str,
                     f"Meeting note '{filename}' cannot sit directly in 2-areas/meetings/.")
            return
        if len(parts) == 4:
            parent_folder = parts[2]
            is_transcript = _TRANSCRIPT_FILE_RE.fullmatch(filename) is not None
            if not is_md and not is_transcript:
                return
            prefix = f"{parent_folder}-"
            stem, suffix = Path(filename).stem, Path(filename).suffix
            if not filename.startswith(prefix) or suffix != suffix.lower() or not is_valid_md_stem(stem):
                _add(findings, "invalid-meeting-file-name", "error", rel_str,
                     f"Meeting file '{filename}' must start with '{prefix}' in lowercase kebab-case.")
            return

    if area == "email":
        if not is_md:
            return
        if len(parts) == 3:
            if filename != "00-email-index.md":
                m = _EMAIL_SUMMARY_RE.fullmatch(filename)
                if m is None or _parse_valid_date(m.group(1), m.group(2), m.group(3)) is None:
                    _add(findings, "invalid-email-file-name", "error", rel_str,
                         f"File '{filename}' at 2-areas/email/ root must be 00-email-index.md or YYYY.MM.DD-email-summary.md.")
            return
        if len(parts) == 4:
            parent_date = parts[2]
            matched = _EMAIL_SUMMARY_RE.fullmatch(filename) or _EMAIL_THREAD_RE.fullmatch(filename)
            if matched is None or _parse_valid_date(matched.group(1), matched.group(2), matched.group(3)) is None:
                _add(findings, "invalid-email-file-name", "error", rel_str,
                     f"Email file '{filename}' must match {parent_date}-email-summary.md or {parent_date}-<slug>-thread.md.")
                return
            file_date = f"{matched.group(1)}.{matched.group(2)}.{matched.group(3)}"
            if file_date != parent_date:
                _add(findings, "invalid-email-file-name", "error", rel_str,
                     f"Email file date '{file_date}' does not match parent folder '{parent_date}'.")
            return

    if area == "calendar":
        if not is_md:
            return
        if len(parts) == 3:
            if filename != "00-calendar-index.md":
                m = _CALENDAR_SUMMARY_RE.fullmatch(filename)
                if m is None or _parse_valid_date(m.group(1), m.group(2), m.group(3)) is None:
                    _add(findings, "invalid-calendar-file-name", "error", rel_str,
                         f"File '{filename}' at 2-areas/calendar/ root must be 00-calendar-index.md or we-YYYY.MM.DD-calendar-summary.md.")
            return
        if len(parts) == 4:
            parent_week = parts[2]
            sm = _CALENDAR_SUMMARY_RE.fullmatch(filename)
            if sm is not None:
                valid = _parse_valid_date(sm.group(1), sm.group(2), sm.group(3)) is not None
                summary_week = f"we-{sm.group(1)}.{sm.group(2)}.{sm.group(3)}"
                if not valid or summary_week != parent_week:
                    _add(findings, "invalid-calendar-file-name", "error", rel_str,
                         f"Calendar summary '{filename}' must match parent folder '{parent_week}'.")
                return
            em = _CALENDAR_EVENT_RE.fullmatch(filename)
            if em is None or _parse_valid_date(em.group(1), em.group(2), em.group(3)) is None:
                _add(findings, "invalid-calendar-file-name", "error", rel_str,
                     f"Calendar file '{filename}' must match {parent_week}-calendar-summary.md or YYYY.MM.DD-<slug>-event.md.")
            return

    if is_md and not is_valid_md_stem(Path(filename).stem):
        _add(findings, "non-kebab-case-name", "error", rel_str,
             f"Markdown filename '{filename}' must use lowercase kebab-case.")


def check_resource_file(rel_file: Path, filename: str, findings: list[VaultFinding]) -> None:
    """Validate file naming rules inside 3-resources/."""
    parts = rel_file.parts
    rel_str = rel_file.as_posix()
    resource = parts[1]
    if "attachments" in parts[2:-1]:
        return
    if resource == "templates":
        if filename.startswith("."):
            return
        if not _is_valid_template_filename(filename):
            _add(findings, "non-kebab-case-name", "error", rel_str,
                 f"Template file '{filename}' must use lowercase kebab-case (including lowercase extension).")
            return
        if filename != "00-templates-index.md" and not Path(filename).stem.endswith("-template"):
            _add(findings, "template-missing-suffix", "warning", rel_str,
                 f"Template file '{filename}' does not end with '-template{Path(filename).suffix}'.")
        return
    if not filename.lower().endswith(".md"):
        return
    if resource == "goals" and _GOALS_FILE_RE.fullmatch(filename):
        return
    if not is_valid_md_stem(Path(filename).stem):
        _add(findings, "non-kebab-case-name", "error", rel_str,
             f"Markdown filename '{filename}' must use lowercase kebab-case.")


def check_people_and_org_structure(vault_root: Path, findings: list[VaultFinding]) -> None:
    """Validate 3-resources/people/ summaries and 3-resources/organization/ hierarchical indexes."""
    people_dir = vault_root / "3-resources" / "people"
    if people_dir.is_dir():
        if not (people_dir / "00-people-index.md").is_file():
            _add(findings, "missing-people-index", "warning", "3-resources/people/00-people-index.md",
                 "Missing people roster summary file '00-people-index.md'.")
        for child in sorted(people_dir.iterdir()):
            if child.is_dir() and not child.name.startswith(".") and not (people_dir / f"{child.name}.md").is_file():
                _add(findings, "person-folder-missing-summary", "error", f"3-resources/people/{child.name}",
                     f"Person folder '3-resources/people/{child.name}/' has no matching summary '3-resources/people/{child.name}.md'.")

    org_dir = vault_root / "3-resources" / "organization"
    if org_dir.is_dir():
        if not (org_dir / "00-organization-index.md").is_file():
            _add(findings, "missing-organization-index", "warning", "3-resources/organization/00-organization-index.md",
                 "Missing organization root index '00-organization-index.md'.")
        for dirpath, dirnames, filenames in os.walk(org_dir):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
            current = Path(dirpath)
            if current == org_dir:
                continue
            unit, parent = current.name, current.parent.name
            if f"00-{unit}-index.md" not in filenames and f"00-{parent}-{unit}-index.md" not in filenames:
                rel_unit = current.relative_to(vault_root).as_posix()
                _add(findings, "missing-org-unit-index", "warning", rel_unit,
                     f"Organization unit '{rel_unit}/' is missing '00-{unit}-index.md'.")


def naming_rules() -> tuple[str, ...]:
    """Primary export matching module filename naming_rules.py."""
    return (
        "kebab-case",
        "daily-plans",
        "meetings",
        "email",
        "calendar-week-ending",
        "decisions",
        "people",
        "organization",
        "templates",
        "goals",
    )
