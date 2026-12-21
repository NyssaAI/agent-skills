"""Unit tests for the file-triage scoring, planning, execution, and payload-preservation engine."""

from __future__ import annotations

import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from file_triage.executor import apply_triage
from file_triage.planner import explain_file, plan_triage, render_plan_markdown
from manage_vault.validator import init_vault

TEMP_ROOT = ROOT / ".temp" / "tests"


class FileTriageTests(unittest.TestCase):
    def setUp(self) -> None:
        TEMP_ROOT.mkdir(parents=True, exist_ok=True)
        self._tmp = tempfile.TemporaryDirectory(dir=TEMP_ROOT)
        self.base = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_para_inbox_and_external_drop_move_and_copy(self) -> None:
        vault = self.base / "para-vault"
        init_vault(vault, preset="para")
        (vault / "1-projects" / "2026.12.01-alpha-launch").mkdir(parents=True)

        inbox_note = vault / "0-inbox" / "launch-update.md"
        inbox_note.write_text(
            "---\nfiling-hint: 1-projects/2026.12.01-alpha-launch\ncontext: Weekly sync\n---\n\n# Launch Update\n\n- [ ] Ship v1\n",
            encoding="utf-8",
        )
        ambiguous_note = vault / "0-inbox" / "vague.md"
        ambiguous_note.write_text("# Random thought\n\nUnsure where this belongs.\n", encoding="utf-8")

        plan = plan_triage(None, vault)
        md = render_plan_markdown(plan)
        self.assertIn("launch-update.md", md)
        self.assertEqual(len(plan.items), 2)

        res = apply_triage(None, vault, dry_run=False)
        self.assertEqual(res.applied_count, 1)
        self.assertEqual(res.held_count, 1)
        filed = vault / "1-projects" / "2026.12.01-alpha-launch" / "launch-update.md"
        self.assertTrue(filed.is_file())
        self.assertFalse(inbox_note.exists())
        self.assertTrue(ambiguous_note.is_file())
        filed_text = filed.read_text(encoding="utf-8")
        self.assertNotIn("filing-hint:", filed_text)
        self.assertIn("## Capture Context", filed_text)

        # External drop folder: move by default, preserve raw .eml bytes
        drop = self.base / "downloads"
        drop.mkdir()
        raw_eml = b"From: alice@example.com\r\nDate: Fri, 18 Dec 2026 10:00:00 +0000\r\nSubject: Q4 Budget\r\n\r\nBody.\r\n"
        eml_path = drop / "budget-note.eml"
        eml_path.write_bytes(raw_eml)
        orig_hash = hashlib.sha256(raw_eml).hexdigest()

        drop_res = apply_triage(drop, vault, dry_run=False, copy_mode=False, allow_new_folders=True)
        self.assertEqual(drop_res.applied_count, 1)
        self.assertFalse(eml_path.exists())
        moved_emls = list((vault / "2-areas" / "email").rglob("*.eml"))
        self.assertEqual(len(moved_emls), 1)
        self.assertEqual(hashlib.sha256(moved_emls[0].read_bytes()).hexdigest(), orig_hash)

        # External drop folder with --copy leaves source intact
        copy_eml = drop / "copied-thread.eml"
        copy_eml.write_bytes(raw_eml)
        copy_res = apply_triage(drop, vault, dry_run=False, copy_mode=True, allow_new_folders=True)
        self.assertEqual(copy_res.applied_count, 1)
        self.assertTrue(copy_eml.is_file())

    def test_standard_preset_triage_and_explain(self) -> None:
        vault = self.base / "std-vault"
        init_vault(vault, preset="standard")
        (vault / "projects" / "2026.12.01-website-refresh").mkdir(parents=True)
        capture = vault / "inbox" / "Refresh Plan.md"
        capture.write_text(
            "---\nfiling-destination: projects/2026.12.01-website-refresh\n---\n\n# Refresh Plan\n",
            encoding="utf-8",
        )
        explained = explain_file(capture, vault, preset_override="standard")
        self.assertEqual(explained["preset"], "standard")
        self.assertEqual(explained["decision"]["action"], "move")

        res = apply_triage(None, vault, dry_run=False, preset_override="standard")
        self.assertEqual(res.applied_count, 1)
        self.assertTrue((vault / "projects" / "2026.12.01-website-refresh" / "refresh-plan.md").is_file())


if __name__ == "__main__":
    unittest.main()
