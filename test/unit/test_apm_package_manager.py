"""Responsibility: Phase 4.1 unit tests for Agent Package Manager (APM) lockfiles, host merger, Screen 3 TUI, and publisher."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

REPOSITORY = Path(__file__).resolve().parents[2]
SRC_DIR = REPOSITORY / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from package_manager.apm_tui import build_apm_viewmodel, main as apm_cli_main  # noqa: E402
from package_manager.publisher import pack_package, publish_to_catalog, scaffold_package  # noqa: E402
from package_manager.resolver import (  # noqa: E402
    install_package,
    pin_package,
    remove_package,
    update_package,
    verify_packages,
)
from package_manager.skill_toggles import build_skills_viewmodel, set_skill_enabled  # noqa: E402


class ApmPackageManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        (REPOSITORY / ".temp/tests").mkdir(parents=True, exist_ok=True)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(dir=REPOSITORY / ".temp/tests")
        self.sandbox = Path(self._tmp.name)
        self.fake_home = self.sandbox / "home"
        self.fake_vault = self.sandbox / "vault"
        self.fake_home.mkdir()
        self.fake_vault.mkdir()
        (self.fake_vault / "0-inbox").mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_scaffold_publish_install_pin_non_destructive_host_merge_tamper_and_remove(self) -> None:
        # Pre-seed user Claude settings.json and Codex config.toml to verify zero user clobbering
        claude_dir = self.fake_home / ".claude"
        claude_dir.mkdir(parents=True)
        (claude_dir / "settings.json").write_text(
            json.dumps(
                {
                    "hooks": {"SessionStart": [{"command": "echo user-custom-hook"}]},
                    "mcpServers": {"user-db": {"command": "npx", "args": ["user-db-mcp"]}},
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        codex_dir = self.fake_home / ".codex"
        codex_dir.mkdir(parents=True)
        (codex_dir / "config.toml").write_text(
            'model = "gpt-5"\n\n[mcp_servers.user_keep]\ncommand = "user-mcp"\n',
            encoding="utf-8",
        )

        # 1. Scaffold v0.1.0 package, pack, and publish to local catalog.json
        pkg_src = self.sandbox / "demo-pkg"
        scaffold_res = scaffold_package(pkg_src, package_name="demo-pkg", version="0.1.0", description="Demo skill package.")
        self.assertTrue(scaffold_res["passed"])

        catalog_file = self.sandbox / "catalog.json"
        dist_dir = self.sandbox / "dist"
        pub_res = publish_to_catalog(pkg_src, catalog_path=catalog_file, output_dir=dist_dir)
        self.assertTrue(pub_res["passed"])
        self.assertTrue(catalog_file.is_file())

        # Secret leak in package source must fail closed during pack_package!
        leaked_pkg = self.sandbox / "leaked-pkg"
        scaffold_package(leaked_pkg, package_name="leaked-pkg", version="0.1.0", description="Leak test.")
        (leaked_pkg / "skills" / "leaked-pkg" / "SKILL.md").write_text(
            "---\nname: leaked-pkg\ndescription: test\n---\n> [!IMPORTANT] Scope Directive\n> Test\nsk-lf-secret1234567890abcdef\n## Verification\n- [ ] ok\n",
            encoding="utf-8",
        )
        bad_pack = pack_package(leaked_pkg, output_dir=dist_dir)
        self.assertFalse(bad_pack["passed"])

        # Block installing into vault_root
        vault_install = install_package(
            "demo-pkg",
            user_home=self.fake_home,
            catalog_path=catalog_file,
            target_workspace=self.fake_vault,
            vault_root=self.fake_vault,
            hosts=("claude-code", "codex"),
        )
        self.assertFalse(vault_install["passed"])

        # 2. Install v0.1.0 globally from catalog across AGY, Claude Code, Codex, Cursor, Hermes
        inst = install_package(
            "demo-pkg",
            user_home=self.fake_home,
            catalog_path=catalog_file,
            hosts=("antigravity", "claude-code", "codex", "cursor", "hermes"),
            pin=True,
        )
        self.assertTrue(inst["passed"], inst)
        lock_path = self.fake_home / ".nyssa-ai" / "packages" / "lock.json"
        self.assertTrue(lock_path.is_file())

        # Verify user's existing Claude hook & MCP server survived intact
        merged_claude = json.loads((claude_dir / "settings.json").read_text(encoding="utf-8"))
        self.assertIn("user-db", merged_claude["mcpServers"])
        self.assertTrue(
            any("user-custom-hook" in json.dumps(item) for item in merged_claude["hooks"]["SessionStart"])
        )
        merged_codex = (codex_dir / "config.toml").read_text(encoding="utf-8")
        self.assertIn('[mcp_servers.user_keep]', merged_codex)

        # 3. Publish v0.2.0; pinned package must refuse update until unpinned
        manifest_file = pkg_src / "plugin.json"
        manifest_data = json.loads(manifest_file.read_text(encoding="utf-8"))
        manifest_data["version"] = "0.2.0"
        manifest_file.write_text(json.dumps(manifest_data, indent=2) + "\n", encoding="utf-8")
        publish_to_catalog(pkg_src, catalog_path=catalog_file, output_dir=dist_dir)

        blocked_upd = update_package("demo-pkg", user_home=self.fake_home, catalog_path=catalog_file)
        self.assertTrue(blocked_upd["skipped_pinned"])

        pin_package("demo-pkg", user_home=self.fake_home, pinned=False)
        allowed_upd = update_package("demo-pkg", user_home=self.fake_home, catalog_path=catalog_file)
        self.assertTrue(allowed_upd["passed"])
        self.assertEqual(allowed_upd["version"], "0.2.0")

        # 4. Tab 3 APM Web Console view-model parity check
        vm = build_apm_viewmodel(user_home=self.fake_home, catalog_path=catalog_file)
        self.assertTrue(vm["lock_healthy"])
        pkgs_vm = vm["packages"]
        assert isinstance(pkgs_vm, list)
        self.assertEqual(pkgs_vm[0]["name"], "demo-pkg")

        # 5. Tamper detection via verify_packages
        installed_skill = self.fake_home / ".claude" / "plugins" / "demo-pkg" / "skills" / "demo-pkg" / "SKILL.md"
        original_skill_bytes = installed_skill.read_bytes()
        installed_skill.write_text("tampered\n", encoding="utf-8")
        tamper_check = verify_packages(user_home=self.fake_home)
        self.assertFalse(tamper_check["passed"])
        installed_skill.write_bytes(original_skill_bytes)
        clean_check = verify_packages(user_home=self.fake_home)
        self.assertTrue(clean_check["passed"])

        # 6. Remove package prunes package entries while leaving user entries untouched
        rm_res = remove_package("demo-pkg", user_home=self.fake_home)
        self.assertTrue(rm_res["passed"])
        after_claude = json.loads((claude_dir / "settings.json").read_text(encoding="utf-8"))
        self.assertIn("user-db", after_claude["mcpServers"])
        self.assertTrue(
            any("user-custom-hook" in json.dumps(item) for item in after_claude["hooks"]["SessionStart"])
        )

        # CLI --json parity check
        rc = apm_cli_main(["list", "--user-home", str(self.fake_home), "--json"])
        self.assertEqual(rc, 0)

    def test_install_subskill_from_multi_skill_claude_plugin_repo_synthesizes_manifest_and_filters_skills(self) -> None:
        # Simulate langfuse/skills layout: .claude-plugin/plugin.json + multiple skills under skills/*
        multi_repo = self.sandbox / "langfuse-skills-repo"
        (multi_repo / ".claude-plugin").mkdir(parents=True)
        (multi_repo / ".claude-plugin" / "plugin.json").write_text(
            json.dumps(
                {
                    "name": "langfuse",
                    "description": "Official Langfuse skills for tracing, prompts, and evals.",
                    "version": "1.15.0",
                    "author": {"name": "Langfuse", "email": "support@langfuse.com"},
                    "homepage": "https://langfuse.com",
                    "repository": "https://github.com/langfuse/skills",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        for skill_slug in ("langfuse", "migrate-to-langfuse"):
            s_dir = multi_repo / "skills" / skill_slug
            s_dir.mkdir(parents=True)
            (s_dir / "SKILL.md").write_text(
                f"---\nname: {skill_slug}\ndescription: Skill {skill_slug}\n---\n# {skill_slug}\n",
                encoding="utf-8",
            )

        res = install_package(
            str(multi_repo),
            user_home=self.fake_home,
            hosts=("antigravity", "claude-code", "codex", "cursor"),
            subskill="langfuse",
        )
        self.assertTrue(res["passed"], res)
        self.assertEqual(res["name"], "langfuse")
        self.assertEqual(res["version"], "1.15.0")

        # Antigravity projection has clean root plugin.json and ONLY the requested 'langfuse' skill
        agy_dst = self.fake_home / ".gemini" / "config" / "plugins" / "langfuse"
        self.assertTrue((agy_dst / "plugin.json").is_file())
        self.assertTrue((agy_dst / "skills" / "langfuse" / "SKILL.md").is_file())
        self.assertFalse((agy_dst / "skills" / "migrate-to-langfuse").exists())
        agy_manifest = json.loads((agy_dst / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(agy_manifest["author"], {"name": "Langfuse"})
        self.assertTrue(verify_packages(user_home=self.fake_home)["passed"])

    def test_selective_skill_toggle_prunes_and_restores_host_files_and_companion_rules_with_zero_drift(self) -> None:
        inst = install_package(
            str(REPOSITORY),
            user_home=self.fake_home,
            hosts=("antigravity", "codex"),
        )
        self.assertTrue(inst["passed"], inst)
        agy_plugin = self.fake_home / ".gemini" / "config" / "plugins" / "agent-skills"
        self.assertTrue((agy_plugin / "skills" / "write-like-me" / "SKILL.md").is_file())
        self.assertTrue((agy_plugin / "rules" / "writing-voice.md").is_file())

        # Turn off write-like-me -> prunes skill + companion writing-voice.md rule across hosts, keeps store copy & 0 drift
        off_res = set_skill_enabled(user_home=self.fake_home, skill_name="write-like-me", enabled=False, repo_root=REPOSITORY)
        self.assertTrue(off_res["passed"], off_res)
        self.assertFalse((agy_plugin / "skills" / "write-like-me").exists())
        self.assertFalse((agy_plugin / "rules" / "writing-voice.md").exists())
        self.assertTrue((agy_plugin / "skills" / "manage-vault" / "SKILL.md").is_file())
        self.assertTrue(verify_packages(user_home=self.fake_home)["passed"])

        vm_off = build_skills_viewmodel(user_home=self.fake_home, repo_root=REPOSITORY)
        skills_list = vm_off["skills"]
        assert isinstance(skills_list, list)
        wlm_row = next(s for s in skills_list if isinstance(s, dict) and s.get("name") == "write-like-me")
        self.assertFalse(wlm_row["enabled"])
        self.assertGreater(int(str(vm_off["saved_tokens"])), 0)

        # Re-installing / updating preserves disabled skill preference from config.json!
        reinst = install_package(str(REPOSITORY), user_home=self.fake_home, hosts=("antigravity", "codex"))
        self.assertTrue(reinst["passed"])
        self.assertFalse((agy_plugin / "skills" / "write-like-me").exists())
        self.assertTrue(verify_packages(user_home=self.fake_home)["passed"])

        # Turn write-like-me back on -> restores from canonical store immediately
        on_res = set_skill_enabled(user_home=self.fake_home, skill_name="write-like-me", enabled=True, repo_root=REPOSITORY)
        self.assertTrue(on_res["passed"], on_res)
        self.assertTrue((agy_plugin / "skills" / "write-like-me" / "SKILL.md").is_file())
        self.assertTrue((agy_plugin / "rules" / "writing-voice.md").is_file())
        self.assertTrue(verify_packages(user_home=self.fake_home)["passed"])

        # Headless Agent Chat CLI parity for Guided Setup (zero browser needed)
        chat_vault = self.sandbox / "chat-vault"
        setup_rc = apm_cli_main(
            [
                "setup",
                "--repo-root",
                str(REPOSITORY),
                "--user-home",
                str(self.fake_home),
                "--vault-root",
                str(chat_vault),
                "--voice-scope",
                "global",
                "--install-scope",
                "global",
                "--hosts",
                "codex",
                "--enable-telemetry",
                "--apply",
                "--json",
            ]
        )
        self.assertEqual(setup_rc, 0)
        self.assertTrue((chat_vault / "inbox").is_dir())
        cfg_doc = json.loads((self.fake_home / ".nyssa-ai" / "agent-skills" / "config.json").read_text(encoding="utf-8"))
        self.assertTrue(cfg_doc["telemetry"]["enabled"])


if __name__ == "__main__":
    unittest.main()
