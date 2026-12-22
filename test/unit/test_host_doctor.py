"""Responsibility: Verify F-00.03 installed harness-adapter health and Three-Scope boundary diagnostics."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from host_doctor.doctor import diagnose_hosts, report_to_dict  # noqa: E402


class HostDoctorTests(unittest.TestCase):
    def setUp(self) -> None:
        (ROOT / ".temp/tests").mkdir(parents=True, exist_ok=True)
        self._tmp = tempfile.TemporaryDirectory(dir=ROOT / ".temp/tests")
        self.sandbox = Path(self._tmp.name)
        self.fake_home = self.sandbox / "home"
        self.fake_repo = self.sandbox / "repo"
        self.target_ws = self.sandbox / "workspace"
        self.fake_vault = self.sandbox / "vault"
        for d in (self.fake_home, self.fake_repo, self.target_ws, self.fake_vault):
            d.mkdir()
        (self.fake_repo / "plugin.json").write_text(
            json.dumps({"name": "agent-skills", "version": "0.7.9"}),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_detects_self_loaded_repo_trees_and_vault_nyssa_ai_pollution(self) -> None:
        (self.fake_repo / ".agents").mkdir()
        (self.fake_vault / ".nyssa-ai").mkdir()
        (self.fake_vault / ".temp").mkdir()

        report = diagnose_hosts(
            repo_root=self.fake_repo,
            user_home=self.fake_home,
            target_workspace=self.target_ws,
            vault_root=self.fake_vault,
        )
        self.assertFalse(report.passed)
        rule_ids = {f.rule_id for f in report.root_findings}
        self.assertIn("ROOT-SELF-LOAD", rule_ids)
        self.assertIn("VAULT-NYSSA-POLLUTION", rule_ids)

    def test_distinguishes_session_start_hosts_from_on_demand_static_hosts(self) -> None:
        agy_dir = self.target_ws / ".agents" / "plugins" / "agent-skills"
        (agy_dir / "hooks").mkdir(parents=True)
        (agy_dir / "plugin.json").write_text(
            json.dumps({"name": "agent-skills", "version": "0.7.9"}),
            encoding="utf-8",
        )
        (agy_dir / "hooks.json").write_text(
            json.dumps({"agent-skills": {"SessionStart": [{"type": "command", "command": 'python "./hooks/session-start.py"'}]}}),
            encoding="utf-8",
        )
        (agy_dir / "hooks" / "session-start.py").write_text("print('ok')\n", encoding="utf-8")

        cursor_dir = self.fake_home / ".cursor" / "plugins" / "agent-skills"
        (cursor_dir / ".cursor-plugin").mkdir(parents=True)
        (cursor_dir / ".cursor-plugin" / "plugin.json").write_text(
            json.dumps({"name": "agent-skills", "version": "0.7.9"}),
            encoding="utf-8",
        )

        outdated_hermes = self.target_ws / ".hermes" / "plugins" / "agent-skills"
        outdated_hermes.mkdir(parents=True)
        (outdated_hermes / "plugin.yaml").write_text('name: "agent-skills"\nversion: "0.7.1"\n', encoding="utf-8")

        report = diagnose_hosts(
            repo_root=self.fake_repo,
            user_home=self.fake_home,
            target_workspace=self.target_ws,
            vault_root=self.fake_vault,
        )
        by_host = {h.host: h for h in report.hosts}
        self.assertTrue(by_host["antigravity"].installed)
        self.assertEqual(by_host["antigravity"].hook_delivery, "session_start_active")
        self.assertTrue(by_host["antigravity"].healthy)

        self.assertTrue(by_host["cursor"].installed)
        self.assertEqual(by_host["cursor"].hook_delivery, "on_demand_foundation")
        self.assertTrue(by_host["cursor"].healthy)

        self.assertTrue(by_host["hermes"].installed)
        self.assertFalse(by_host["hermes"].healthy)
        self.assertTrue(len(by_host["hermes"].repair_steps) > 0)

        as_dict = report_to_dict(report)
        self.assertEqual(as_dict["expected_version"], "0.7.9")

    def test_detects_claude_and_codex_marketplace_cache_installations(self) -> None:
        claude_cache = self.fake_home / ".claude" / "plugins" / "cache" / "nyssaai" / "agent-skills" / "0.7.9"
        (claude_cache / ".claude-plugin").mkdir(parents=True)
        (claude_cache / "hooks").mkdir(parents=True)
        (claude_cache / ".claude-plugin" / "plugin.json").write_text(
            json.dumps({"name": "agent-skills", "version": "0.7.9"}),
            encoding="utf-8",
        )
        (claude_cache / "hooks" / "hooks.json").write_text("{}", encoding="utf-8")
        (claude_cache / "hooks" / "session-start.py").write_text("print('ok')\n", encoding="utf-8")
        (self.fake_home / ".claude" / "plugins" / "installed_plugins.json").write_text(
            json.dumps(
                {
                    "version": 2,
                    "plugins": {
                        "agent-skills@nyssaai": [
                            {"scope": "user", "installPath": str(claude_cache), "version": "0.7.9"}
                        ]
                    },
                }
            ),
            encoding="utf-8",
        )

        codex_cache = self.fake_home / ".codex" / "plugins" / "cache" / "nyssaai" / "agent-skills" / "0.7.9"
        (codex_cache / ".codex-plugin").mkdir(parents=True)
        (codex_cache / "hooks").mkdir(parents=True)
        (codex_cache / ".codex-plugin" / "plugin.json").write_text(
            json.dumps({"name": "agent-skills", "version": "0.7.9"}),
            encoding="utf-8",
        )
        (codex_cache / "hooks" / "hooks.json").write_text("{}", encoding="utf-8")
        (codex_cache / "hooks" / "session-start.py").write_text("print('ok')\n", encoding="utf-8")

        report = diagnose_hosts(
            repo_root=self.fake_repo,
            user_home=self.fake_home,
            target_workspace=None,
            vault_root=self.fake_vault,
        )
        by_host = {h.host: h for h in report.hosts}
        self.assertTrue(by_host["claude-code"].installed)
        self.assertEqual(by_host["claude-code"].installed_version, "0.7.9")
        self.assertEqual(by_host["claude-code"].hook_delivery, "session_start_active")
        self.assertTrue(by_host["claude-code"].healthy)

        self.assertTrue(by_host["codex"].installed)
        self.assertEqual(by_host["codex"].installed_version, "0.7.9")
        self.assertEqual(by_host["codex"].hook_delivery, "session_start_active")
        self.assertTrue(by_host["codex"].healthy)


if __name__ == "__main__":
    unittest.main()
