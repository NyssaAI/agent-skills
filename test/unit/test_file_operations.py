"""Responsibility: Verify F-01.02 hash-verified file operations/journals and F-01.03 reference-safe link repair."""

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

from file_operations.executor import (  # noqa: E402
    execute_file_operations,
    resume_file_operations,
    rollback_file_operations,
)
from file_operations.link_repair import repair_markdown_links  # noqa: E402


class FileOperationsAndLinkRepairTests(unittest.TestCase):
    def setUp(self) -> None:
        (ROOT / ".temp/tests").mkdir(parents=True, exist_ok=True)
        self._tmp = tempfile.TemporaryDirectory(dir=ROOT / ".temp/tests")
        self.sandbox = Path(self._tmp.name)
        self.workspace = self.sandbox / "workspace"
        self.plugin_root = self.sandbox / "readonly-plugin"
        self.workspace.mkdir()
        self.plugin_root.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_rejects_plugin_root_writes_and_vault_nyssa_ai_destinations(self) -> None:
        src = self.workspace / "note.md"
        src.write_text("hello", encoding="utf-8")

        bad_plugin = execute_file_operations(
            operation="copy",
            pairs=[(src, self.plugin_root / "note.md")],
            active_root=self.workspace,
            plugin_root=self.plugin_root,
        )
        self.assertFalse(bad_plugin.passed)
        self.assertFalse((self.plugin_root / "note.md").exists())

        bad_vault = execute_file_operations(
            operation="move",
            pairs=[(src, self.workspace / ".nyssa-ai" / "config.json")],
            active_root=self.workspace,
            is_vault_root=True,
        )
        self.assertFalse(bad_vault.passed)
        self.assertTrue(src.exists())

    def test_collision_suffix_identical_retry_rollback_and_resume(self) -> None:
        a = self.workspace / "inbox" / "report.md"
        b = self.workspace / "inbox" / "summary.md"
        a.parent.mkdir(parents=True)
        a.write_text("incoming report v2", encoding="utf-8")
        b.write_text("summary payload", encoding="utf-8")

        existing = self.workspace / "archive" / "report.md"
        existing.parent.mkdir(parents=True)
        existing.write_text("distinct older report", encoding="utf-8")

        interrupted = execute_file_operations(
            operation="move",
            pairs=[(a, existing), (b, self.workspace / "archive" / "summary.md")],
            active_root=self.workspace,
            op_id="batch-01",
            inject_fail_after=1,
        )
        self.assertFalse(interrupted.passed)
        self.assertEqual(existing.read_text(encoding="utf-8"), "distinct older report")
        self.assertTrue((self.workspace / "archive" / "report-2.md").is_file())
        self.assertTrue(b.is_file())

        resumed = resume_file_operations(active_root=self.workspace, op_id="batch-01")
        self.assertTrue(resumed.passed)
        self.assertFalse(a.exists())
        self.assertFalse(b.exists())
        self.assertEqual((self.workspace / "archive" / "report-2.md").read_text(encoding="utf-8"), "incoming report v2")
        self.assertEqual((self.workspace / "archive" / "summary.md").read_text(encoding="utf-8"), "summary payload")

        rolled_back = rollback_file_operations(active_root=self.workspace, op_id="batch-01")
        self.assertTrue(rolled_back.passed)
        self.assertEqual(a.read_text(encoding="utf-8"), "incoming report v2")
        self.assertEqual(b.read_text(encoding="utf-8"), "summary payload")
        self.assertEqual(existing.read_text(encoding="utf-8"), "distinct older report")
        self.assertFalse((self.workspace / "archive" / "report-2.md").exists())

    def test_move_vs_copy_link_repair_preserves_uuid_anchors_and_fenced_code(self) -> None:
        index_md = self.workspace / "index.md"
        guide_md = self.workspace / "docs" / "guide.md"
        target_md = self.workspace / "docs" / "ref.md"
        guide_md.parent.mkdir(parents=True)

        target_md.write_text("# Ref\n", encoding="utf-8")
        index_md.write_text(
            "See [Guide](docs/guide.md#intro) <!-- ref: 11111111-2222-3333-4444-555555555555 -->\n"
            "```markdown\n[Example](docs/guide.md)\n```\n",
            encoding="utf-8",
        )
        guide_md.write_text(
            "# Guide\n## Intro\nCheck [Ref](ref.md) <!-- id: aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee -->\n",
            encoding="utf-8",
        )

        copied_dest = self.workspace / "archive" / "2026" / "guide-copy.md"
        copy_res = execute_file_operations(
            operation="copy",
            pairs=[(guide_md, copied_dest)],
            active_root=self.workspace,
            op_id="copy-01",
            repair_links=True,
        )
        self.assertTrue(copy_res.passed)
        self.assertIn("[Guide](docs/guide.md#intro)", index_md.read_text(encoding="utf-8"))
        self.assertIn("[Ref](../../docs/ref.md)", copied_dest.read_text(encoding="utf-8"))
        self.assertIn("<!-- id: aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee -->", copied_dest.read_text(encoding="utf-8"))

        moved_dest = self.workspace / "handbook" / "deep" / "guide.md"
        move_res = execute_file_operations(
            operation="move",
            pairs=[(guide_md, moved_dest)],
            active_root=self.workspace,
            op_id="move-01",
            repair_links=True,
        )
        self.assertTrue(move_res.passed)
        updated_index = index_md.read_text(encoding="utf-8")
        self.assertIn("[Guide](handbook/deep/guide.md#intro)", updated_index)
        self.assertIn("<!-- ref: 11111111-2222-3333-4444-555555555555 -->", updated_index)
        self.assertIn("```markdown\n[Example](docs/guide.md)\n```", updated_index)
        self.assertIn("[Ref](../../docs/ref.md)", moved_dest.read_text(encoding="utf-8"))

        direct = repair_markdown_links(self.workspace, {}, dry_run=True)
        self.assertEqual(direct.modified_files, ())

    def test_bundled_skill_cli_executes_plan_and_execute(self) -> None:
        cli_script = ROOT / "skills" / "manage-file-operations" / "scripts" / "file_ops.py"
        self.assertTrue(cli_script.is_file())
        src = self.workspace / "a.txt"
        dst = self.workspace / "sub" / "a.txt"
        src.write_text("cli-data", encoding="utf-8")
        proc = subprocess.run(
            [
                sys.executable,
                str(cli_script),
                "execute",
                "--operation",
                "move",
                "--active-root",
                str(self.workspace),
                "--pair",
                f"{src}::{dst}",
                "--json",
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["passed"])
        self.assertTrue(dst.is_file())

    def test_path_qualified_wikilinks_preserve_vault_relative_paths_across_folder_and_stem_moves(self) -> None:
        idx = self.workspace / "index.md"
        src1 = self.workspace / "0-inbox" / "archive" / "plan.md"
        src2 = self.workspace / "3-resources" / "tech" / "agents-2025.09.17-guide.md"
        src1.parent.mkdir(parents=True)
        src2.parent.mkdir(parents=True)
        src1.write_text("# Plan\n", encoding="utf-8")
        src2.write_text("# Guide\n", encoding="utf-8")
        idx.write_text(
            "- [[0-inbox/archive/plan|Plan]]\n"
            "- [[3-resources/tech/agents-2025.09.17-guide|Guide]]\n",
            encoding="utf-8",
        )
        dst1 = self.workspace / "4-archives" / "plan.md"
        dst2 = self.workspace / "3-resources" / "tech" / "2025.09.17-agents-guide.md"
        res = execute_file_operations(
            operation="move",
            pairs=[(src1, dst1), (src2, dst2)],
            active_root=self.workspace,
            op_id="wikilink-qual-01",
            repair_links=True,
        )
        self.assertTrue(res.passed)
        updated = idx.read_text(encoding="utf-8")
        self.assertIn("[[4-archives/plan|Plan]]", updated)
        self.assertIn("[[3-resources/tech/2025.09.17-agents-guide|Guide]]", updated)


if __name__ == "__main__":
    unittest.main()
