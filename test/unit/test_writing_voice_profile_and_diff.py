"""Responsibility: Verify F-03.03 privacy-guarded voice profile scaffolding and F-03.04 edit-diff rule extraction."""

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

from writing_voice.edit_diff import extract_rules_from_edit_diff  # noqa: E402
from writing_voice.profile_manager import (  # noqa: E402
    scaffold_voice_profile,
    validate_voice_profile,
)


class WritingVoiceProfileAndDiffTests(unittest.TestCase):
    def setUp(self) -> None:
        (ROOT / ".temp/tests").mkdir(parents=True, exist_ok=True)
        self._tmp = tempfile.TemporaryDirectory(dir=ROOT / ".temp/tests")
        self.sandbox = Path(self._tmp.name)
        self.fake_home = self.sandbox / "home"
        self.fake_repo = self.sandbox / "repo"
        self.fake_vault = self.sandbox / "vault"
        self.fake_plugin = self.sandbox / "plugin"
        for d in (self.fake_home, self.fake_repo, self.fake_vault, self.fake_plugin):
            d.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_blocks_vault_and_plugin_roots_and_enforces_repo_gitignore_privacy(self) -> None:
        blocked_vault = scaffold_voice_profile(
            scope="vault_root",
            vault_root=self.fake_vault,
            user_home=self.fake_home,
        )
        self.assertFalse(blocked_vault.passed)
        self.assertFalse((self.fake_vault / ".nyssa-ai").exists())

        blocked_plugin = scaffold_voice_profile(
            scope="plugin_root",
            plugin_root=self.fake_plugin,
            user_home=self.fake_home,
        )
        self.assertFalse(blocked_plugin.passed)

        unignored_repo = scaffold_voice_profile(
            scope="repo_root",
            repo_root=self.fake_repo,
            user_home=self.fake_home,
            shared_repo_profile=False,
        )
        self.assertFalse(unignored_repo.passed)
        self.assertFalse((self.fake_repo / ".nyssa-ai").exists())

        (self.fake_repo / ".gitignore").write_text(".nyssa-ai/agent-skills/writing-voice/\n", encoding="utf-8")
        guarded_repo = scaffold_voice_profile(
            scope="repo_root",
            repo_root=self.fake_repo,
            user_home=self.fake_home,
        )
        self.assertTrue(guarded_repo.passed)
        voice_file = self.fake_repo / ".nyssa-ai" / "agent-skills" / "writing-voice" / "VOICE.md"
        self.assertTrue(voice_file.is_file())

        valid = validate_voice_profile(voice_file.parent)
        self.assertTrue(valid.passed)

        updated = scaffold_voice_profile(
            scope="repo_root",
            repo_root=self.fake_repo,
            user_home=self.fake_home,
            overwrite=True,
        )
        self.assertTrue(updated.passed)
        self.assertIsNotNone(updated.backup_dir)
        self.assertTrue((Path(str(updated.backup_dir)) / "VOICE.md").is_file())

        (voice_file.parent / "STYLE.md").write_text("retired", encoding="utf-8")
        retired_check = validate_voice_profile(voice_file.parent)
        self.assertFalse(retired_check.passed)

    def test_extracts_stylistic_rules_from_edit_diffs_and_ignores_factual_or_quoted_changes(self) -> None:
        factual_draft = (
            "Meeting scheduled for 2026-12-01 with $400 budget.\n"
            "> We should leverage this pivotal moment — immediately!\n"
        )
        factual_edited = (
            "Meeting scheduled for 2026-12-15 with $750 budget.\n"
            "> We should leverage this pivotal moment — immediately!\n"
        )
        factual_res = extract_rules_from_edit_diff(factual_draft, factual_edited)
        self.assertEqual(factual_res.candidates, ())
        self.assertGreaterEqual(factual_res.ignored_factual_edits, 1)

        style_draft = (
            "Basically, our release — version 2 — is ready to ship today.\n\n"
            "Basically, the migration actually finished ahead of target — zero errors.\n"
        )
        style_edited = (
            "Our release (version 2) is ready to ship today.\n\n"
            "The migration finished ahead of target: zero errors.\n"
        )
        style_res = extract_rules_from_edit_diff(style_draft, style_edited, scratch_root=self.fake_repo)
        kinds = {c.rule_kind for c in style_res.candidates}
        terms = {c.pattern_or_term.lower() for c in style_res.candidates}
        self.assertIn("banned_terms", kinds)
        self.assertIn("basically", terms)
        self.assertIsNotNone(style_res.staged_preview_path)
        self.assertTrue(Path(str(style_res.staged_preview_path)).is_file())

        cli = ROOT / "skills" / "write-like-me" / "scripts" / "lint_style.py"
        d_file = self.sandbox / "draft.md"
        e_file = self.sandbox / "edited.md"
        d_file.write_text(style_draft, encoding="utf-8")
        e_file.write_text(style_edited, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(cli), "diff-edits", str(d_file), str(e_file), "--json"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        parsed = json.loads(proc.stdout)
        self.assertGreaterEqual(len(parsed["candidates"]), 1)


if __name__ == "__main__":
    unittest.main()
