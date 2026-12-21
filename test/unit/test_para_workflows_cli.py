"""Responsibility: Phase 4.1 unit tests for PARA 0-inbox filing, 4-archives lifecycle, and automatic L0/L1 MOC indexing."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

REPOSITORY = Path(__file__).resolve().parents[2]
SRC_DIR = REPOSITORY / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from manage_vault.archive_manager import archive_item, reactivate_item  # noqa: E402
from manage_vault.frontmatter_rules import parse_markdown_frontmatter  # noqa: E402
from manage_vault.inbox_filer import file_inbox  # noqa: E402
from manage_vault.moc_indexer import sync_mocs  # noqa: E402
from manage_vault.validator import init_vault, main as vault_cli_main, validate_vault  # noqa: E402


class ParaWorkflowsCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        (REPOSITORY / ".temp/tests").mkdir(parents=True, exist_ok=True)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(dir=REPOSITORY / ".temp/tests")
        self.vault = Path(self._tmp.name) / "vault"
        init_vault(self.vault, today="2026-12-19")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_file_inbox_folds_hints_holds_ambiguous_and_avoids_shadow_archive_or_auto_tasks(self) -> None:
        proj_dir = self.vault / "1-projects" / "alpha-launch"
        proj_dir.mkdir(parents=True)
        (proj_dir / "project-index.md").write_text(
            "---\ntype: project\nstate: in-progress\n---\n\n# Alpha Launch\n",
            encoding="utf-8",
        )

        resolved_note = self.vault / "0-inbox" / "kickoff-capture.md"
        resolved_note.write_text(
            "---\n"
            "type: note\n"
            "document-maturity: raw\n"
            "filing-hint: 1-projects/alpha-launch\n"
            "context: Captured right after design review\n"
            "---\n\n"
            "# Kickoff Capture\n\n"
            "- [ ] Follow up with security team on OAuth scopes\n",
            encoding="utf-8",
        )

        ambiguous_note = self.vault / "0-inbox" / "mystery-idea.md"
        ambiguous_note.write_text(
            "---\ntype: note\ndocument-maturity: raw\n---\n\n# Mystery Idea\n\nUnmapped brainstorm.\n",
            encoding="utf-8",
        )

        report = file_inbox(self.vault)
        self.assertEqual(report.filed_count, 1)
        self.assertEqual(report.held_count, 1)
        self.assertFalse((self.vault / "0-inbox" / "archive").exists())
        self.assertFalse(resolved_note.exists())
        self.assertTrue(ambiguous_note.is_file())

        dest_note = proj_dir / "kickoff-capture.md"
        self.assertTrue(dest_note.is_file())
        dest_text = dest_note.read_text(encoding="utf-8")
        fm, body = parse_markdown_frontmatter(dest_text)
        assert fm is not None
        self.assertNotIn("filing-hint", fm)
        self.assertNotIn("context", fm)
        self.assertEqual(fm.get("document-maturity"), "raw")
        self.assertIn("Captured right after design review", body)
        self.assertIn("1-projects/alpha-launch", body)

        filed_item = next(item for item in report.items if item.status == "filed")
        self.assertTrue(any("Follow up with security team" in act for act in filed_item.candidate_actions))
        task_files = [
            p for p in self.vault.rglob("*.md")
            if "type: task" in p.read_text(encoding="utf-8", errors="ignore")
        ]
        self.assertEqual(task_files, [])

    def test_archive_project_note_source_record_collision_blocks_and_reactivation(self) -> None:
        proj = self.vault / "1-projects" / "q4-migration"
        proj.mkdir(parents=True)
        (proj / "project-index.md").write_text(
            "---\ntype: project\nstate: completed\n---\n\n# Q4 Migration\n\nSee [Task](cutover-task.md).\n",
            encoding="utf-8",
        )
        (proj / "cutover-task.md").write_text(
            "---\ntype: task\nstate: completed\n---\n\n# Cutover Task\n\n## Definition of Done\n- [x] Shipped\n",
            encoding="utf-8",
        )
        area_note = self.vault / "2-areas" / "decisions" / "2026.12.19-adr-storage.md"
        area_note.write_text(
            "---\ntype: decision\ndocument-maturity: established\n---\n\n# ADR\n\nLinks to [Q4](../../1-projects/q4-migration/project-index.md).\n",
            encoding="utf-8",
        )

        res_proj = archive_item(self.vault, "1-projects/q4-migration", reason="Project shipped", archived_date="2026-12-19")
        self.assertTrue(res_proj.passed)
        self.assertFalse(proj.exists())
        archived_proj = self.vault / "4-archives" / "q4-migration"
        self.assertTrue((archived_proj / "project-index.md").is_file())
        self.assertTrue((archived_proj / "cutover-task.md").is_file())
        self.assertFalse((self.vault / "4-archives" / "projects").exists())

        idx_fm, _ = parse_markdown_frontmatter((archived_proj / "project-index.md").read_text(encoding="utf-8"))
        task_fm, _ = parse_markdown_frontmatter((archived_proj / "cutover-task.md").read_text(encoding="utf-8"))
        assert idx_fm is not None and task_fm is not None
        self.assertEqual(idx_fm.get("archived"), "2026-12-19")
        self.assertEqual(idx_fm.get("archived-from"), "1-projects/q4-migration")
        self.assertEqual(idx_fm.get("archive-reason"), "Project shipped")
        self.assertNotIn("archived", task_fm)
        self.assertIn("../../4-archives/q4-migration/project-index.md", area_note.read_text(encoding="utf-8"))

        # Colliding project folder in 4-archives halts without merging
        dup_proj = self.vault / "1-projects" / "q4-migration"
        dup_proj.mkdir(parents=True)
        (dup_proj / "project-index.md").write_text("---\ntype: project\nstate: cancelled\n---\n# Dup\n", encoding="utf-8")
        collision_res = archive_item(self.vault, "1-projects/q4-migration", reason="Duplicate slug")
        self.assertFalse(collision_res.passed)
        self.assertTrue(dup_proj.is_dir())
        (dup_proj / "project-index.md").unlink()
        dup_proj.rmdir()

        # Block auto-archiving Area MOC and daily-plans
        area_moc = self.vault / "2-areas" / "decisions" / "00-decisions-index.md"
        area_moc.write_text("---\ntype: moc\ndocument-maturity: draft\n---\n# Decisions\n", encoding="utf-8")
        blocked_moc = archive_item(self.vault, "2-areas/decisions/00-decisions-index.md", reason="Stale")
        self.assertFalse(blocked_moc.passed)
        self.assertTrue(area_moc.is_file())

        daily_plan = self.vault / "2-areas" / "daily-plans" / "2026-12-19.md"
        daily_plan.write_text("---\ntype: daily-plan\nstate: completed\n---\n# Plan\n", encoding="utf-8")
        blocked_plan = archive_item(self.vault, "2-areas/daily-plans/2026-12-19.md", reason="Old plan")
        self.assertFalse(blocked_plan.passed)
        self.assertTrue(daily_plan.is_file())

        # Native Source Record (.eml) keeps untouched bytes + companion metadata markdown
        eml_dir = self.vault / "2-areas" / "email" / "2026" / "12"
        eml_dir.mkdir(parents=True)
        eml_path = eml_dir / "vendor-quote.eml"
        raw_eml = b"Message-ID: <abc@vendor.example>\r\nSubject: Quote\r\n\r\nExact body bytes.\r\n"
        eml_path.write_bytes(raw_eml)
        eml_hash = hashlib.sha256(raw_eml).hexdigest()

        eml_res = archive_item(self.vault, "2-areas/email/2026/12/vendor-quote.eml", reason="Vendor retired", archived_date="2026-12-19")
        self.assertTrue(eml_res.passed)
        archived_eml = self.vault / "4-archives" / "vendor-quote.eml"
        self.assertTrue(archived_eml.is_file())
        self.assertEqual(hashlib.sha256(archived_eml.read_bytes()).hexdigest(), eml_hash)
        companion = self.vault / "4-archives" / "vendor-quote-eml-archive-metadata.md"
        self.assertTrue(companion.is_file())
        self.assertIn("2-areas/email/2026/12/vendor-quote.eml", companion.read_text(encoding="utf-8"))

        # Reactivate project moves archive fields into dated body history
        react_res = reactivate_item(
            self.vault,
            "4-archives/q4-migration",
            "1-projects/q4-migration",
            reactivated_date="2026-12-20",
        )
        self.assertTrue(react_res.passed)
        react_idx = self.vault / "1-projects" / "q4-migration" / "project-index.md"
        self.assertTrue(react_idx.is_file())
        r_fm, r_body = parse_markdown_frontmatter(react_idx.read_text(encoding="utf-8"))
        assert r_fm is not None
        self.assertNotIn("archived", r_fm)
        self.assertNotIn("archived-from", r_fm)
        self.assertIn("2026-12-20", r_body)
        self.assertIn("Project shipped", r_body)

    def test_sync_mocs_creates_l0_splits_l1_at_15_prunes_dead_links_and_skips_projects(self) -> None:
        eng_area = self.vault / "2-areas" / "engineering"
        eng_area.mkdir(parents=True)
        for idx in range(16):
            note = eng_area / f"observability-guide-{idx:02d}.md"
            note.write_text(
                f"---\ntype: note\ndocument-maturity: reviewed\nsubtopic: observability\n---\n\n# Guide {idx}\n",
                encoding="utf-8",
            )
        (eng_area / "oncall-rotation.md").write_text(
            "---\ntype: note\ndocument-maturity: established\n---\n\n# Oncall Rotation\n",
            encoding="utf-8",
        )

        # Pre-seed an L0 MOC with a dead link to ensure non-destructive dead-link pruning
        l0_moc = eng_area / "00-engineering-index.md"
        l0_moc.write_text(
            "---\ntype: moc\ncreated: 2026-12-01\ndocument-maturity: draft\n---\n\n"
            "# Engineering Index\n\n- [Deleted Note](deleted-note.md)\n",
            encoding="utf-8",
        )

        # Active project affiliated with engineering area
        proj = self.vault / "1-projects" / "trace-rollout"
        proj.mkdir(parents=True)
        (proj / "project-index.md").write_text(
            "---\ntype: project\nstate: in-progress\narea: engineering\n---\n\n# Trace Rollout\n",
            encoding="utf-8",
        )

        sync_rep = sync_mocs(self.vault, today="2026-12-19", split_threshold=15)
        self.assertGreaterEqual(sync_rep.pruned_links, 1)
        l1_moc = eng_area / "01-observability-index.md"
        self.assertTrue(l0_moc.is_file())
        self.assertTrue(l1_moc.is_file())
        self.assertFalse((proj / "00-trace-rollout-index.md").exists())
        self.assertEqual(list(eng_area.glob("02-*-index.md")), [])

        l0_text = l0_moc.read_text(encoding="utf-8")
        l1_text = l1_moc.read_text(encoding="utf-8")
        self.assertNotIn("deleted-note.md", l0_text)
        self.assertIn("01-observability-index.md", l0_text)
        self.assertIn("oncall-rotation.md", l0_text)
        self.assertIn("../../1-projects/trace-rollout/project-index.md", l0_text)
        # Zero duplication between L0 and L1
        self.assertNotIn("observability-guide-00.md", l0_text)
        self.assertIn("observability-guide-00.md", l1_text)

        # CLI JSON check + full vault validation passes
        exit_code = vault_cli_main(["sync-mocs", str(self.vault), "--json"])
        self.assertEqual(exit_code, 0)
        val_report = validate_vault(self.vault, check_frontmatter=True, check_links=True)
        self.assertTrue(val_report.passed, [f.message for f in val_report.findings])
        _ = json.dumps(val_report.vault_root)


if __name__ == "__main__":
    unittest.main()
