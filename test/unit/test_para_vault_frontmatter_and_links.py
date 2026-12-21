"""Responsibility: Verify F-02.05 PARA vault frontmatter validation, dry-run migrations, and broken link auditing."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from manage_vault.validator import init_vault, validate_vault  # noqa: E402


class ParaVaultFrontmatterAndLinkTests(unittest.TestCase):
    def setUp(self) -> None:
        (ROOT / ".temp/tests").mkdir(parents=True, exist_ok=True)
        self._tmp = tempfile.TemporaryDirectory(dir=ROOT / ".temp/tests")
        self.vault = Path(self._tmp.name) / "vault"
        init_vault(self.vault, seed_indexes=True, today="2026.12.19")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_validates_work_records_without_requiring_document_maturity(self) -> None:
        proj_dir = self.vault / "1-projects" / "2026.12.19-ship-otel"
        proj_dir.mkdir(parents=True)
        (proj_dir / "project-index.md").write_text(
            "---\ntype: project\nstate: in-progress\n---\n# Ship OTel\n\nLink to [Task](t1-wire-exporter.md).\n",
            encoding="utf-8",
        )
        (proj_dir / "t1-wire-exporter.md").write_text(
            "---\ntype: task\nstate: in-progress\n---\n# Wire Exporter\n\nBack to [Project](project-index.md).\n\n"
            "## Definition of Done\n\n- [ ] Export spans <!-- id: 12345678-1234-1234-1234-1234567890ab -->\n",
            encoding="utf-8",
        )
        report = validate_vault(self.vault, check_frontmatter=True, check_links=True)
        errors = [f for f in report.findings if f.severity == "error"]
        self.assertEqual(errors, [])

    def test_flags_retired_task_state_invalid_maturity_and_emits_readonly_migration_diff(self) -> None:
        legacy_task = self.vault / "1-projects" / "legacy-proj" / "t1-old.md"
        legacy_task.parent.mkdir(parents=True)
        original_task_bytes = (
            "---\ntype: task\ntask-state: in-progress\n---\n# Old Task\n\n## Definition of Done\n- [ ] Done\n"
        )
        legacy_task.write_text(original_task_bytes, encoding="utf-8")

        bad_note = self.vault / "3-resources" / "rules" / "coding-guide.md"
        bad_note.write_text(
            "---\ntype: note\ndocument-maturity: developing\n---\n# Coding Guide\n",
            encoding="utf-8",
        )

        report = validate_vault(self.vault, check_frontmatter=True, migrate_dry_run=True)
        self.assertFalse(report.passed)
        rule_ids = {f.rule_id for f in report.findings}
        self.assertIn("PARA-FM-RETIRED-KEY", rule_ids)
        self.assertIn("PARA-FM-MATURITY", rule_ids)
        self.assertEqual(legacy_task.read_text(encoding="utf-8"), original_task_bytes)
        self.assertTrue(any("state: in-progress" in diff for diff in report.migration_diffs.values()))

    def test_detects_broken_links_and_ignores_fenced_code_blocks(self) -> None:
        note = self.vault / "3-resources" / "rules" / "architecture-notes.md"
        note.write_text(
            "---\ntype: note\ndocument-maturity: reviewed\n---\n# Architecture\n\n"
            "Broken [Missing](does-not-exist.md) and broken wikilink [[missing-page]].\n"
            "```markdown\n[Ignored](inside-fence.md)\n[[ignored-wikilink]]\n```\n",
            encoding="utf-8",
        )
        report = validate_vault(self.vault, check_frontmatter=True, check_links=True)
        self.assertFalse(report.passed)
        broken = [f for f in report.findings if f.rule_id == "PARA-LINK-BROKEN"]
        self.assertEqual(len(broken), 2)

        cli = ROOT / "skills" / "manage-vault" / "scripts" / "validate_vault.py"
        proc = subprocess.run(
            [sys.executable, str(cli), "validate", str(self.vault), "--check-frontmatter", "--check-links", "--json"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 1)
        parsed = json.loads(proc.stdout)
        self.assertFalse(parsed["passed"])


if __name__ == "__main__":
    unittest.main()
