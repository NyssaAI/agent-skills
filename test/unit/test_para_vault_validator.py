"""Unit tests for the deterministic PARA vault validator, scaffolder, and CLI."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPOSITORY = Path(__file__).resolve().parents[2]
if str(REPOSITORY / "src") not in sys.path:
    sys.path.insert(0, str(REPOSITORY / "src"))

from manage_vault.validator import (  # noqa: E402
    REQUIRED_AREA_DIRS,
    REQUIRED_RESOURCE_DIRS,
    REQUIRED_TOP_LEVEL_DIRS,
    init_vault,
    validate_vault,
)
from manage_vault.vault_config import load_vault_config  # noqa: E402

SCRIPT_PATH = REPOSITORY / "skills" / "manage-vault" / "scripts" / "validate_vault.py"


class ParaVaultValidatorTests(unittest.TestCase):
    def _scratch_dir(self) -> Path:
        scratch = REPOSITORY / ".temp" / "manage-vault-unit-tests"
        scratch.mkdir(parents=True, exist_ok=True)
        return scratch

    def test_init_vault_creates_mandatory_skeleton_and_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory(dir=self._scratch_dir()) as tmp:
            vault = Path(tmp) / "my-vault"
            report = init_vault(vault, today="2026-12-03")
            self.assertTrue(report.passed, report.findings)
            self.assertEqual(report.error_count, 0)
            self.assertEqual(report.warning_count, 0)

            for top_dir in REQUIRED_TOP_LEVEL_DIRS:
                self.assertTrue((vault / top_dir).is_dir())
            for area in REQUIRED_AREA_DIRS:
                self.assertTrue((vault / "2-areas" / area).is_dir())
            for resource in REQUIRED_RESOURCE_DIRS:
                self.assertTrue((vault / "3-resources" / resource).is_dir())

            people_idx = vault / "3-resources" / "people" / "00-people-index.md"
            org_idx = vault / "3-resources" / "organization" / "00-organization-index.md"
            glossary_md = vault / "3-resources" / "glossary" / "glossary.md"
            self.assertTrue(people_idx.is_file())
            self.assertTrue(org_idx.is_file())
            self.assertTrue(glossary_md.is_file())
            self.assertIn("created: 2026-12-03", people_idx.read_text(encoding="utf-8"))
            self.assertIn("| Term | Aliases |", glossary_md.read_text(encoding="utf-8"))

            # Modify starter files and re-run init -> must not overwrite or recreate
            people_idx.write_text("# Custom People\n", encoding="utf-8")
            glossary_md.write_text("# Custom Glossary\n", encoding="utf-8")
            second = init_vault(vault, today="2026-12-04")
            self.assertTrue(second.passed)
            self.assertEqual(second.created_paths, ())
            self.assertEqual(people_idx.read_text(encoding="utf-8"), "# Custom People\n")
            self.assertEqual(glossary_md.read_text(encoding="utf-8"), "# Custom Glossary\n")

    def test_init_vault_no_seed_indexes_warns_until_indexes_exist(self) -> None:
        with tempfile.TemporaryDirectory(dir=self._scratch_dir()) as tmp:
            vault = Path(tmp) / "no-seed-vault"
            report = init_vault(vault, seed_indexes=False)
            self.assertTrue(report.passed)
            self.assertEqual(report.error_count, 0)
            warning_ids = {f.rule_id for f in report.findings if f.severity == "warning"}
            self.assertIn("missing-people-index", warning_ids)
            self.assertIn("missing-organization-index", warning_ids)

            strict = validate_vault(vault, fail_on_warnings=True)
            self.assertFalse(strict.passed)

    def test_validate_vault_passes_on_rich_canonical_vault(self) -> None:
        with tempfile.TemporaryDirectory(dir=self._scratch_dir()) as tmp:
            vault = Path(tmp) / "canonical-vault"
            init_vault(vault, today="2026-12-03")

            # 1-projects work records + app attachments
            proj = vault / "1-projects" / "2026.12.03-launch"
            (proj / "m1-alpha").mkdir(parents=True)
            (proj / "blockers").mkdir(parents=True)
            (proj / "inputs").mkdir(parents=True)
            (proj / "project-index.md").write_text("# Launch\n", encoding="utf-8")
            (proj / "m1-alpha" / "m1-alpha.md").write_text("# Alpha\n", encoding="utf-8")
            (proj / "m1-alpha" / "t1-setup.md").write_text("# Setup\n", encoding="utf-8")
            (proj / "blockers" / "b1-vendor.md").write_text("# Blocker\n", encoding="utf-8")
            (proj / "inputs" / "Vendor Slide Deck FINAL.pptx").write_bytes(b"pptx")

            # 2-areas/daily-plans
            (vault / "2-areas" / "daily-plans" / "2026.12.03-daily-plan.md").write_text("# Plan\n", encoding="utf-8")

            # 2-areas/meetings (notes, transcript, app recording)
            mtg = vault / "2-areas" / "meetings" / "2026.12.03-weekly-sync"
            mtg.mkdir(parents=True)
            (mtg / "2026.12.03-weekly-sync-notes.md").write_text("# Notes\n", encoding="utf-8")
            (mtg / "2026.12.03-weekly-sync-transcript.vtt").write_text("WEBVTT\n", encoding="utf-8")
            (mtg / "Zoom Recording 2026.mp4").write_bytes(b"mp4")

            # 2-areas/email (day folder, summary, thread, collision, .eml, attachments)
            email_day = vault / "2-areas" / "email" / "2026.12.03"
            (email_day / "attachments").mkdir(parents=True)
            (email_day / "2026.12.03-email-summary.md").write_text("# Summary\n", encoding="utf-8")
            (email_day / "2026.12.03-q4-budget-thread.md").write_text("# Thread\n", encoding="utf-8")
            (email_day / "2026.12.03-q4-budget-2-thread.md").write_text("# Thread 2\n", encoding="utf-8")
            (email_day / "2026.12.03-q4-budget.eml").write_text("From: a@b.com\n", encoding="utf-8")
            (email_day / "attachments" / "Q4 Budget Final.PDF").write_bytes(b"%PDF")

            # 2-areas/calendar (Sunday 2026.12.06 week-ending)
            cal_week = vault / "2-areas" / "calendar" / "we-2026.12.06"
            (cal_week / "attachments").mkdir(parents=True)
            (cal_week / "we-2026.12.06-calendar-summary.md").write_text("# Cal\n", encoding="utf-8")
            (cal_week / "2026.12.03-board-review-event.md").write_text("# Event\n", encoding="utf-8")
            (cal_week / "2026.12.03-board-review.ics").write_text("BEGIN:VCALENDAR\n", encoding="utf-8")
            (cal_week / "attachments" / "Agenda_v2.docx").write_bytes(b"docx")

            # 2-areas/decisions
            (vault / "2-areas" / "decisions" / "2026.12.03-adopt-postgres.md").write_text("# ADR\n", encoding="utf-8")

            # Custom Area
            custom_area = vault / "2-areas" / "finances"
            custom_area.mkdir()
            (custom_area / "00-finances-index.md").write_text("# Finances\n", encoding="utf-8")

            # 3-resources/people (summary + optional folder with PDF)
            (vault / "3-resources" / "people" / "jane-doe.md").write_text("# Jane Doe\n", encoding="utf-8")
            jane_dir = vault / "3-resources" / "people" / "jane-doe"
            jane_dir.mkdir()
            (jane_dir / "Jane_Doe_Resume_2026.pdf").write_bytes(b"%PDF")

            # 3-resources/organization (hierarchical)
            eng = vault / "3-resources" / "organization" / "engineering"
            plat = eng / "platform"
            plat.mkdir(parents=True)
            (eng / "00-engineering-index.md").write_text("# Engineering\n", encoding="utf-8")
            (plat / "00-platform-index.md").write_text("# Platform\n", encoding="utf-8")
            (plat / "architecture-overview.md").write_text("# Arch\n", encoding="utf-8")

            # 3-resources/templates (multi-format)
            tmpl = vault / "3-resources" / "templates"
            (tmpl / "meeting-notes-template.md").write_text("# Template\n", encoding="utf-8")
            (tmpl / "board-deck-template.pptx").write_bytes(b"pptx")
            (tmpl / "budget-template.xlsx").write_bytes(b"xlsx")
            (tmpl / "proposal-template.docx").write_bytes(b"docx")

            # 3-resources/glossary (master table + atomic term notes with aliases & SKOS relationships)
            glossary_dir = vault / "3-resources" / "glossary"
            (glossary_dir / "glossary.md").write_text(
                "---\ntype: moc\ncreated: 2026-12-03\ndocument-maturity: draft\ntags: [glossary]\n---\n\n"
                "# Business Glossary\n\n"
                "| Term | Aliases | Avoid / Retired | Context | Definition |\n"
                "| :--- | :--- | :--- | :--- | :--- |\n"
                "| Annual Recurring Revenue | ARR | Bookings | [[00-engineering-index]] | Normalized yearly subscription revenue. |\n",
                encoding="utf-8",
            )
            (glossary_dir / "customer-metrics.md").write_text(
                "---\ntype: note\ncreated: 2026-12-03\ndocument-maturity: reviewed\ntags: [glossary]\n---\n# Customer Metrics\n",
                encoding="utf-8",
            )
            (glossary_dir / "churn-rate.md").write_text(
                "---\ntype: note\ncreated: 2026-12-03\ndocument-maturity: reviewed\nbroader: \"[[customer-metrics]]\"\ntags: [glossary]\n---\n# Churn Rate\n",
                encoding="utf-8",
            )
            (glossary_dir / "customer-lifetime-value.md").write_text(
                "---\n"
                "type: note\n"
                "created: 2026-12-03\n"
                "document-maturity: reviewed\n"
                "aliases: [CLV, LTV]\n"
                "avoid-synonyms: [Lifetime Billing Total]\n"
                "broader: \"[[customer-metrics]]\"\n"
                "related:\n"
                "  - \"[[churn-rate]]\"\n"
                "contrasts-with:\n"
                "  - \"[[annual-recurring-revenue]]\"\n"
                "tags: [glossary]\n"
                "---\n# Customer Lifetime Value\n",
                encoding="utf-8",
            )

            # 3-resources/rules & goals
            (vault / "3-resources" / "rules" / "vault-filing-rules.md").write_text("# Rules\n", encoding="utf-8")
            (vault / "3-resources" / "goals" / "2026-goals.md").write_text("# 2026\n", encoding="utf-8")
            (vault / "3-resources" / "goals" / "2026-q4-goals.md").write_text("# Q4\n", encoding="utf-8")

            # Ignored dot-folders (.temp, .obsidian)
            (vault / ".temp" / "Bad Name").mkdir(parents=True)
            (vault / ".obsidian" / "WorkSpace.json").parent.mkdir(parents=True, exist_ok=True)
            (vault / ".obsidian" / "WorkSpace.json").write_text("{}\n", encoding="utf-8")

            report = validate_vault(vault, fail_on_warnings=True)
            self.assertTrue(report.passed, [f"{f.rule_id}:{f.path}:{f.message}" for f in report.findings])
            self.assertEqual(report.error_count, 0)
            self.assertEqual(report.warning_count, 0)

    def test_validate_vault_flags_missing_dirs_and_forbidden_paths(self) -> None:
        with tempfile.TemporaryDirectory(dir=self._scratch_dir()) as tmp:
            vault = Path(tmp) / "broken-vault"
            vault.mkdir()
            (vault / ".nyssa-ai").mkdir()
            (vault / "0-inbox" / "archive").mkdir(parents=True)
            (vault / "2-areas").mkdir()
            (vault / "3-resources").mkdir()

            report = validate_vault(vault)
            self.assertFalse(report.passed)
            rule_ids = {f.rule_id for f in report.findings}
            self.assertIn("forbidden-nyssa-config", rule_ids)
            self.assertIn("forbidden-inbox-archive", rule_ids)
            self.assertIn("missing-top-level-dir", rule_ids)
            self.assertIn("missing-required-area", rule_ids)
            self.assertIn("missing-required-resource", rule_ids)

    def test_validate_vault_flags_naming_and_structure_violations(self) -> None:
        with tempfile.TemporaryDirectory(dir=self._scratch_dir()) as tmp:
            vault = Path(tmp) / "bad-names-vault"
            init_vault(vault, today="2026-12-03")

            # Bad daily-plan name
            (vault / "2-areas" / "daily-plans" / "today.md").write_text("# Bad\n", encoding="utf-8")
            # Bad decision name
            (vault / "2-areas" / "decisions" / "adopt-postgres.md").write_text("# Bad\n", encoding="utf-8")
            # Bad meeting folder, stray root .md, mismatched note/transcript
            (vault / "2-areas" / "meetings" / "stray.md").write_text("# Stray\n", encoding="utf-8")
            (vault / "2-areas" / "meetings" / "Weekly_Sync").mkdir()
            good_mtg = vault / "2-areas" / "meetings" / "2026.12.03-sync"
            good_mtg.mkdir()
            (good_mtg / "sync-notes.md").write_text("# Missing date prefix\n", encoding="utf-8")
            (good_mtg / "sync-transcript.txt").write_text("Missing date prefix\n", encoding="utf-8")
            # Bad email folder & mismatched date
            (vault / "2-areas" / "email" / "2026-12-03").mkdir()
            bad_email_day = vault / "2-areas" / "email" / "2026.12.03"
            bad_email_day.mkdir()
            (bad_email_day / "2026.12.02-email-summary.md").write_text("# Wrong date\n", encoding="utf-8")
            # Bad calendar folder (bare date) & non-Sunday warning
            (vault / "2-areas" / "calendar" / "2026.12.03").mkdir()
            non_sun = vault / "2-areas" / "calendar" / "we-2026.12.03"
            non_sun.mkdir()
            (non_sun / "we-2026.12.06-calendar-summary.md").write_text("# Mismatch\n", encoding="utf-8")
            # Person folder missing summary
            (vault / "3-resources" / "people" / "john-smith").mkdir()
            # Multi-format template casing violation + missing -template suffix warning
            (vault / "3-resources" / "templates" / "Board Deck.pptx").write_bytes(b"pptx")
            (vault / "3-resources" / "templates" / "brief.docx").write_bytes(b"docx")
            # Non-kebab directory and .md file
            (vault / "3-resources" / "rules" / "Bad_Rule.md").write_text("# Bad\n", encoding="utf-8")

            report = validate_vault(vault)
            self.assertFalse(report.passed)
            by_rule = {f.rule_id for f in report.findings}
            for expected in (
                "invalid-daily-plan-name",
                "invalid-decision-name",
                "invalid-meeting-location",
                "invalid-meeting-folder",
                "invalid-meeting-file-name",
                "invalid-email-folder",
                "invalid-email-file-name",
                "invalid-calendar-folder",
                "calendar-week-ending-not-sunday",
                "invalid-calendar-file-name",
                "person-folder-missing-summary",
                "non-kebab-case-name",
                "template-missing-suffix",
            ):
                self.assertIn(expected, by_rule, f"Expected rule {expected} in {sorted(by_rule)}")

    def test_validate_vault_flags_glossary_violations(self) -> None:
        with tempfile.TemporaryDirectory(dir=self._scratch_dir()) as tmp:
            vault = Path(tmp) / "bad-glossary-vault"
            init_vault(vault, today="2026-12-03")
            glossary_dir = vault / "3-resources" / "glossary"
            (glossary_dir / "glossary.md").unlink()

            (glossary_dir / "term-a.md").write_text(
                "---\n"
                "type: note\n"
                "aliases: [CLV, SharedAlias]\n"
                "avoid-synonyms: [clv]\n"
                "broader: \"[[term-a]]\"\n"
                "related: [\"[[nonexistent-term]]\"]\n"
                "---\n# Term A\n",
                encoding="utf-8",
            )
            (glossary_dir / "term-b.md").write_text(
                "---\n"
                "type: note\n"
                "aliases: [sharedalias]\n"
                "---\n# Term B\n",
                encoding="utf-8",
            )

            report = validate_vault(vault)
            self.assertFalse(report.passed)
            by_rule = {f.rule_id for f in report.findings}
            for expected in (
                "missing-glossary-file",
                "glossary-duplicate-alias",
                "glossary-synonym-conflict",
                "glossary-self-reference",
                "glossary-broken-term-link",
            ):
                self.assertIn(expected, by_rule, f"Expected {expected} in {sorted(by_rule)}")

    def test_layered_config_extends_required_dirs_without_dropping_defaults(self) -> None:
        with tempfile.TemporaryDirectory(dir=self._scratch_dir()) as tmp:
            root = Path(tmp)
            home = root / "home"
            repo = root / "repo"
            (home / ".nyssa-ai" / "agent-skills").mkdir(parents=True)
            (repo / ".nyssa-ai" / "agent-skills").mkdir(parents=True)
            (home / ".nyssa-ai" / "agent-skills" / "config.json").write_text(
                json.dumps({"paraVault": {"extraRequiredAreas": ["reviews"]}}),
                encoding="utf-8",
            )
            (repo / ".nyssa-ai" / "agent-skills" / "config.json").write_text(
                json.dumps({"paraVault": {"extraRequiredResources": ["playbooks"]}}),
                encoding="utf-8",
            )

            cfg, sources = load_vault_config(repo_root=repo, user_home=home)
            self.assertIn("reviews", cfg.required_areas)
            self.assertIn("playbooks", cfg.required_resources)
            for default_area in REQUIRED_AREA_DIRS:
                self.assertIn(default_area, cfg.required_areas)
            for default_res in REQUIRED_RESOURCE_DIRS:
                self.assertIn(default_res, cfg.required_resources)
            self.assertEqual(len(sources), 3)

    def test_cli_wrapper_init_and_validate(self) -> None:
        with tempfile.TemporaryDirectory(dir=self._scratch_dir()) as tmp:
            vault = Path(tmp) / "cli-vault"
            init_proc = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), "init", str(vault), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(init_proc.returncode, 0, init_proc.stderr + init_proc.stdout)
            init_data = json.loads(init_proc.stdout)
            self.assertTrue(init_data["passed"])
            self.assertGreater(len(init_data["created_paths"]), 0)

            val_proc = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), "validate", str(vault), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(val_proc.returncode, 0, val_proc.stderr + val_proc.stdout)
            val_data = json.loads(val_proc.stdout)
            self.assertTrue(val_data["passed"])
            self.assertEqual(val_data["error_count"], 0)


if __name__ == "__main__":
    unittest.main()
