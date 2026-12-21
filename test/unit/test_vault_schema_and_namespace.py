"""Unit tests for spanning-tree VaultLayout schema, shared vaults.json envelope, standard preset, and fix-case."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from manage_vault.archive_manager import archive_item  # noqa: E402
from manage_vault.case_fixer import fix_folder_casing  # noqa: E402
from manage_vault.moc_indexer import sync_mocs  # noqa: E402
from manage_vault.validator import init_vault, validate_vault  # noqa: E402
from manage_vault.vault_schema import (  # noqa: E402
    effective_moc_enabled,
    load_preset_layout,
    parse_vault_layout,
    resolve_role_path,
    validate_spanning_tree,
)
from manage_vault.vaults_namespace import resolve_active_vault, save_vault_binding  # noqa: E402
from setup_doctor.chat_renderer import build_chat_ui_snapshot, render_chat_ui_markdown  # noqa: E402


class TestVaultSchemaAndNamespace(unittest.TestCase):
    """Verify spanning-tree validation, non-PARA standard vaults, shared vaults.json, and tabular Chat UI."""

    def test_shipped_presets_are_valid_spanning_trees(self) -> None:
        for preset in ("para", "standard"):
            layout = load_preset_layout(preset)
            self.assertEqual(validate_spanning_tree(layout), ())
        std = load_preset_layout("standard")
        self.assertEqual(resolve_role_path(std, "projects"), "projects")
        self.assertEqual(resolve_role_path(std, "dailyPlans"), "daily-plans")
        self.assertEqual(resolve_role_path(std, "templates"), "templates")
        self.assertEqual(resolve_role_path(std, "glossary"), "glossary")
        self.assertEqual(resolve_role_path(std, "archives"), "archives")
        notes_node = next(n for n in std.folders if n.id == "notes")
        self.assertTrue(effective_moc_enabled(notes_node))
        proj_folder = next(n for n in std.folders if n.id == "project-folder")
        self.assertFalse(effective_moc_enabled(proj_folder))

    def test_spanning_tree_detects_cycles_orphans_and_moc_index_conflict(self) -> None:
        bad = parse_vault_layout(
            {
                "schemaVersion": 1,
                "preset": "custom",
                "conventions": {"folderCase": "kebab-case", "timeBoundFolderPattern": "YYYY.MM.DD-<slug>", "nonKebabDiagnostic": "warn-and-offer-fix", "singleWorkingHome": True},
                "roles": {"inbox": "missing-id"},
                "folders": [
                    {"id": "a", "parentId": "b", "segment": "a", "nodeKind": "static", "order": 1},
                    {"id": "b", "parentId": "a", "segment": "b", "nodeKind": "static", "order": 2},
                    {"id": "c", "parentId": "ghost", "segment": "c", "nodeKind": "static", "order": 3, "moc": True, "indexFile": "c.md"},
                ],
            }
        )
        errs = validate_spanning_tree(bad)
        self.assertTrue(any("Cycle" in e for e in errs))
        self.assertTrue(any("Orphan" in e for e in errs))
        self.assertTrue(any("both moc=true" in e for e in errs))
        self.assertTrue(any("Role 'inbox'" in e for e in errs))

    def test_standard_vault_init_moc_archive_and_fix_case(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "my-files"
            init_rep = init_vault(vault, preset="standard")
            self.assertTrue(init_rep.passed)
            self.assertTrue((vault / "glossary" / "glossary.md").is_file())
            self.assertFalse((vault / "1-projects").exists())

            (vault / "notes" / "alpha-note.md").write_text("---\ntype: note\n---\n# Alpha\n", encoding="utf-8")
            moc_rep = sync_mocs(vault, layout=load_preset_layout("standard"))
            self.assertTrue((vault / "notes" / "00-notes-index.md").is_file())
            self.assertIn("notes/00-notes-index.md", moc_rep.created_mocs)

            proj = vault / "projects" / "2026.12.21-demo"
            proj.mkdir(parents=True)
            (proj / "project-index.md").write_text("---\ntype: project\nstate: completed\n---\n# Demo\n", encoding="utf-8")
            arch = archive_item(vault, "projects/2026.12.21-demo", reason="Done", layout=load_preset_layout("standard"))
            self.assertTrue(arch.passed)
            self.assertTrue((vault / "archives" / "2026.12.21-demo" / "project-index.md").is_file())

            mixed = vault / "Client Work"
            mixed.mkdir()
            (mixed / "brief.md").write_text("# Brief\n", encoding="utf-8")
            val_rep = validate_vault(vault, preset="standard")
            self.assertTrue(val_rep.passed)
            self.assertTrue(any(f.rule_id == "VAULT-FOLDER-CASE" and f.severity == "warning" for f in val_rep.findings))

            fix_rep = fix_folder_casing(vault, apply=True)
            self.assertEqual(fix_rep.renamed_count, 1)
            self.assertTrue((vault / "client-work" / "brief.md").is_file())

    def test_shared_vaults_manifest_precedence_and_tabular_chat_ui(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            repo = Path(tmp) / "repo"
            g_vault = Path(tmp) / "global-files"
            p_vault = Path(tmp) / "project-files"
            for d in (home, repo, g_vault, p_vault):
                d.mkdir(parents=True)

            save_vault_binding(user_home=home, vault_root=g_vault, preset="standard", scope="global")
            manifest = (home / ".nyssa-ai" / "config-manifest.json").read_text(encoding="utf-8")
            self.assertIn('"namespaceRegistry"', manifest)
            self.assertIn('"configurationDirectory"', manifest)

            b1 = resolve_active_vault(user_home=home, repo_root=repo)
            self.assertEqual(b1.vault_root, g_vault.resolve())
            self.assertEqual(b1.preset, "standard")

            save_vault_binding(user_home=home, vault_root=p_vault, preset="para", scope="project", repo_root=repo)
            b2 = resolve_active_vault(user_home=home, repo_root=repo)
            self.assertEqual(b2.vault_root, p_vault.resolve())
            self.assertEqual(b2.preset, "para")

            snap = build_chat_ui_snapshot(user_home=home, repo_root=ROOT, vault_root=g_vault, platform_name="linux", env={})
            md = render_chat_ui_markdown(snap)
            self.assertIn("| # | Status | Skill | Package | Tokens | Summary |", md)
            self.assertIn("| Scope / Feature | Path / Profile | Status | Detail |", md)


if __name__ == "__main__":
    unittest.main()
