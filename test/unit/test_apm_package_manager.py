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
from package_manager.host_inventory import (  # noqa: E402
    deduplicate_shared_baseline_across_dirs,
    discover_external_installed_packages,
    read_apm_agent_preferences,
)
from package_manager.publisher import pack_package, publish_to_catalog, scaffold_package  # noqa: E402
from package_manager.resolver import (  # noqa: E402
    install_package,
    list_packages,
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

    def test_multi_host_list_marketplace_cache_baseline_dedup_and_apm_prefs(self) -> None:
        # 1. Verify list_packages reports every host on multi-host lock.json packages
        pkg_src = self.sandbox / "multi-pkg"
        self.assertTrue(scaffold_package(pkg_src, package_name="multi-pkg", version="0.1.0", description="Multi-host test.")["passed"])
        inst = install_package(str(pkg_src), user_home=self.fake_home, hosts=("antigravity", "claude-code", "codex"))
        self.assertTrue(inst["passed"], inst)
        listed = {str(p["name"]): p for p in list_packages(user_home=self.fake_home)}
        self.assertIn("multi-pkg", listed)
        host_names = {str(h["host"]) for h in listed["multi-pkg"]["hosts"]}  # type: ignore[index]
        self.assertEqual(host_names, {"antigravity", "claude-code", "codex"})

        # 2. Verify external marketplace-cache discovery and build_skills_viewmodel across Claude & Codex
        claude_cache = self.fake_home / ".claude" / "plugins" / "cache" / "nyssaai" / "agent-skills" / "0.9.0"
        (claude_cache / "skills" / "manage-file-operations").mkdir(parents=True)
        (claude_cache / "plugin.json").write_text(json.dumps({"name": "agent-skills", "version": "0.9.0"}), encoding="utf-8")
        (claude_cache / "skills" / "manage-file-operations" / "SKILL.md").write_text("---\nname: manage-file-operations\n---\n", encoding="utf-8")
        (self.fake_home / ".claude" / "plugins" / "installed_plugins.json").write_text(
            json.dumps({"version": 2, "plugins": {"agent-skills@nyssaai": [{"installPath": str(claude_cache), "version": "0.9.0"}]}}),
            encoding="utf-8",
        )
        codex_cache = self.fake_home / ".codex" / "plugins" / "cache" / "nyssaai" / "agent-skills" / "0.9.0"
        (codex_cache / "skills" / "manage-file-operations").mkdir(parents=True)
        (codex_cache / "plugin.json").write_text(json.dumps({"name": "agent-skills", "version": "0.9.0"}), encoding="utf-8")
        (codex_cache / "skills" / "manage-file-operations" / "SKILL.md").write_text("---\nname: manage-file-operations\n---\n", encoding="utf-8")

        ext = {str(p["name"]): p for p in discover_external_installed_packages(self.fake_home)}
        self.assertIn("agent-skills", ext)
        ext_hosts = {str(h["host"]) for h in ext["agent-skills"]["hosts"]}  # type: ignore[index]
        self.assertTrue({"claude-code", "codex"}.issubset(ext_hosts))

        vm = build_skills_viewmodel(user_home=self.fake_home, repo_root=REPOSITORY)
        first_hosts = vm["skills"][0]["hosts"]  # type: ignore[index]
        self.assertIn("claude-code", first_hosts)
        self.assertIn("codex", first_hosts)

        # 3. Verify canonical agent-skills-first nyssa-baseline.md deduplication
        plugins_root = self.sandbox / "dedup-plugins"
        for pname in ("agent-skills", "plugin-builder", "product-factory"):
            rdir = plugins_root / pname / "rules"
            rdir.mkdir(parents=True)
            (rdir / "nyssa-baseline.md").write_text("# Shared Baseline\n", encoding="utf-8")
        pruned = deduplicate_shared_baseline_across_dirs([plugins_root / p for p in ("plugin-builder", "product-factory", "agent-skills")])
        self.assertEqual(len(pruned), 2)
        self.assertTrue((plugins_root / "agent-skills" / "rules" / "nyssa-baseline.md").is_file())
        self.assertFalse((plugins_root / "plugin-builder" / "rules" / "nyssa-baseline.md").exists())
        self.assertFalse((plugins_root / "product-factory" / "rules" / "nyssa-baseline.md").exists())

        # 4. Verify read_apm_agent_preferences prefers agent-skills/config.json over legacy vps-operations/config.json
        legacy_cfg = self.fake_home / ".nyssa-ai" / "vps-operations" / "config.json"
        legacy_cfg.parent.mkdir(parents=True, exist_ok=True)
        legacy_cfg.write_text(json.dumps({"apm": {"setupCompleted": True, "defaultScope": "global"}}), encoding="utf-8")
        self.assertEqual(read_apm_agent_preferences(self.fake_home).get("defaultScope"), "global")
        canonical_cfg = self.fake_home / ".nyssa-ai" / "agent-skills" / "config.json"
        canonical_cfg.parent.mkdir(parents=True, exist_ok=True)
        canonical_cfg.write_text(json.dumps({"apm": {"setupCompleted": True, "defaultScope": "project"}}), encoding="utf-8")
        self.assertEqual(read_apm_agent_preferences(self.fake_home).get("defaultScope"), "project")

    def test_machine_inventory_provenance_dev_ahead_and_unified_search(self) -> None:
        from package_manager.machine_inventory import build_machine_inventory, render_machine_inventory_markdown
        from package_manager.package_search import render_search_results_markdown, search_packages_and_skills

        # Seed APM config, marketplace cache, lockfile, Claude/Antigravity/Copilot plugin, +dev git repo, and !npx skill
        cfg_file = self.fake_home / ".nyssa-ai" / "agent-skills" / "config.json"
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text(
            json.dumps(
                {
                    "apm": {
                        "agents": {
                            "claude": {"treatment": "apm-managed"},
                            "gemini-antigravity": {"treatment": "apm-managed"},
                            "codex": {"treatment": "apm-managed"},
                            "copilot": {"treatment": "apm-managed"},
                            "hermes": {"treatment": "read-only-inventory"},
                        }
                    }
                }
            ),
            encoding="utf-8",
        )
        mkt_dir = self.fake_home / ".apm" / "cache" / "marketplace"
        mkt_dir.mkdir(parents=True, exist_ok=True)
        (mkt_dir / "nyssaai-private.json").write_text(
            json.dumps({"plugins": [{"name": "product-factory", "version": "0.2.0", "description": "Factory"}]}),
            encoding="utf-8",
        )
        (self.fake_home / ".apm" / "apm.lock.yaml").write_text(
            "apm_version: 0.39.3\ndependencies:\n- repo_url: NyssaAI/product-factory\n  name: product-factory\n  version: 0.2.0\n",
            encoding="utf-8",
        )
        for pdir in (
            self.fake_home / ".gemini" / "config" / "plugins" / "product-factory",
            self.fake_home / ".agents" / "plugins" / "product-factory",
            self.fake_home / ".claude" / "plugins" / "cache" / "nyssaai-private" / "product-factory" / "0.2.0",
            self.fake_home / ".codex" / "plugins" / "cache" / "nyssaai-private" / "product-factory" / "0.2.0",
        ):
            pdir.mkdir(parents=True, exist_ok=True)
            (pdir / "plugin.json").write_text(json.dumps({"name": "product-factory", "version": "0.2.0"}), encoding="utf-8")

        # Fake dev repo ahead of v0.2.0
        dev_root = self.sandbox / "dev-repos"
        git_dir = dev_root / "product-factory" / ".git"
        (git_dir / "refs" / "heads").mkdir(parents=True)
        (git_dir / "refs" / "tags").mkdir(parents=True)
        (git_dir / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        (git_dir / "refs" / "heads" / "main").write_text("bbbbbbb\n", encoding="utf-8")
        (git_dir / "refs" / "tags" / "v0.2.0").write_text("aaaaaaa\n", encoding="utf-8")

        # Seed !npx skill in ~/.agents/skills/langfuse + .skill-lock.json (missing from ~/.claude/skills -> DRIFT(-))
        lf_dir = self.fake_home / ".agents" / "skills" / "langfuse"
        lf_dir.mkdir(parents=True)
        (lf_dir / "SKILL.md").write_text("---\nname: langfuse\n---\n# Langfuse\n", encoding="utf-8")
        (self.fake_home / ".agents" / ".skill-lock.json").write_text(
            json.dumps({"skills": {"langfuse": {"source": "langfuse/skills", "commit": "e2b82c9d"}}}),
            encoding="utf-8",
        )

        inv = build_machine_inventory(user_home=self.fake_home, dev_repos_root=dev_root)
        self.assertIn("packages", inv)
        md = render_machine_inventory_markdown(inv)
        self.assertIn("0.2.0+dev", md)
        self.assertIn("! npx", md)
        self.assertIn("DRIFT(-)", md)

        # Unified search merges marketplace + skills.sh and outputs apm install -g targets
        fake_skills_sh = json.dumps({"skills": [{"source": "langfuse/skills", "skillId": "langfuse", "installs": 24200}]})
        srch = search_packages_and_skills("langfuse", user_home=self.fake_home, http_get=lambda _u: fake_skills_sh)
        smd = render_search_results_markdown(srch)
        self.assertIn("langfuse/skills --skill langfuse", smd)
        self.assertIn("skills.sh", smd)


if __name__ == "__main__":
    unittest.main()
