"""Responsibility: Phase 4.1 unit tests for the zero-dep Python loopback Web Console server, CSRF guard, and 4-tab API."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
import urllib.error
import urllib.request

REPOSITORY = Path(__file__).resolve().parents[2]
SRC_DIR = REPOSITORY / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from package_manager.apm_tui import main as apm_cli_main  # noqa: E402
from setup_doctor.doctor_dashboard import build_doctor_viewmodel, repair_host_drift  # noqa: E402
from setup_doctor.setup_wizard import (  # noqa: E402
    apply_setup_plan,
    build_chat_ui_snapshot,
    build_setup_plan,
    render_chat_ui_markdown,
    resolve_config_ui_preference,
)
from setup_doctor.web_server import start_web_console_server  # noqa: E402


class SetupDoctorWebConsoleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        (REPOSITORY / ".temp/tests").mkdir(parents=True, exist_ok=True)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(dir=REPOSITORY / ".temp/tests")
        self.sandbox = Path(self._tmp.name)
        self.fake_home = self.sandbox / "home"
        self.fake_vault = self.sandbox / "vault"
        self.fake_home.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _http_get(self, url: str) -> tuple[int, str]:
        with urllib.request.urlopen(url, timeout=10) as resp:  # noqa: S310
            return int(resp.status), resp.read().decode("utf-8")

    def _http_post(self, url: str, payload: dict[str, object], token: str | None) -> tuple[int, dict[str, object]]:
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["X-Nyssa-Token"] = token
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310
                loaded: object = json.loads(resp.read().decode("utf-8"))
                return int(resp.status), (loaded if isinstance(loaded, dict) else {})
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8", errors="ignore")
            loaded_err: object = json.loads(raw) if raw.strip().startswith("{") else {"error": raw}
            return int(err.code), (loaded_err if isinstance(loaded_err, dict) else {})

    def test_loopback_web_server_serves_spa_enforces_csrf_and_executes_doctor_setup_and_telemetry(self) -> None:
        # Seed drifted Codex plugin version 0.7.0 vs current repo version
        codex_dir = self.fake_home / ".codex" / "plugins" / "agent-skills"
        (codex_dir / ".codex-plugin").mkdir(parents=True)
        (codex_dir / ".codex-plugin" / "plugin.json").write_text(
            json.dumps({"name": "agent-skills", "version": "0.7.0"}) + "\n",
            encoding="utf-8",
        )

        # Seed local fixture for official langfuse/skills companion skill install test
        lf_repo = self.sandbox / "lf-skills"
        (lf_repo / ".claude-plugin").mkdir(parents=True)
        (lf_repo / ".claude-plugin" / "plugin.json").write_text(
            json.dumps({"name": "langfuse", "version": "1.15.0", "description": "Langfuse skill"}) + "\n",
            encoding="utf-8",
        )
        (lf_repo / "skills" / "langfuse").mkdir(parents=True)
        (lf_repo / "skills" / "langfuse" / "SKILL.md").write_text(
            "---\nname: langfuse\ndescription: Langfuse tracing and eval skill\n---\n# Langfuse\n",
            encoding="utf-8",
        )

        picked_calls: list[str | None] = []
        handle = start_web_console_server(
            user_home=self.fake_home,
            repo_root=REPOSITORY,
            initial_tab="telemetry",
            directory_picker=lambda initial: (picked_calls.append(initial) or str(self.fake_vault)),
            langfuse_skill_source=str(lf_repo),
        )
        try:
            self.assertEqual(handle.host, "127.0.0.1")
            self.assertTrue(handle.csrf_token)

            # 1. GET / serves self-contained 4-tab Web Console HTML matching nyssa-ai-site Admin Portal (Primer Zinc + #cc0000 + light/dark + nyssa-mark.svg)
            status_html, html_body = self._http_get(handle.base_url + "/")
            self.assertEqual(status_html, 200)
            self.assertIn("Nyssa AI", html_body)
            self.assertIn("M8 6 20 16V58H8ZM25 20 39 32V46L25 34ZM44 6H56V58L44 48Z", html_body)
            self.assertIn("#cc0000", html_body.lower())
            self.assertIn("--canvas-default: #ffffff", html_body.lower())
            self.assertIn("--canvas-default: #09090b", html_body.lower())
            self.assertIn("theme-toggle", html_body)
            self.assertIn("toggleTheme", html_body)
            self.assertIn("localStorage.getItem('theme')", html_body)
            self.assertNotIn("chat-assist-modal", html_body)
            self.assertIn('data-tab="skills"', html_body)
            self.assertLess(html_body.index('data-tab="skills"'), html_body.index('data-tab="doctor"'))
            self.assertIn("skill-item", html_body)
            self.assertIn("skill-desc", html_body)
            self.assertIn("Home & Doctor", html_body)
            self.assertIn("Guided Setup", html_body)
            self.assertNotIn("APM Packages", html_body)
            self.assertIn("Telemetry & Stores", html_body)
            self.assertIn("path-input-wrap", html_body)
            self.assertIn("path-browse-btn", html_body)

            # 2. GET /api/state returns the 4 configurator view-models (skills, doctor, setup, telemetry)
            status_state, raw_state = self._http_get(handle.base_url + "/api/state")
            self.assertEqual(status_state, 200)
            state: object = json.loads(raw_state)
            assert isinstance(state, dict)
            self.assertIn("skills", state)
            self.assertIn("doctor", state)
            self.assertIn("setup", state)
            self.assertNotIn("apm", state)
            self.assertIn("telemetry", state)

            # 3. POST without or with wrong X-Nyssa-Token fails closed with HTTP 403
            code_missing, _ = self._http_post(
                handle.base_url + "/api/doctor/repair",
                {"host": "codex"},
                token=None,
            )
            self.assertEqual(code_missing, 403)
            code_wrong, _ = self._http_post(
                handle.base_url + "/api/doctor/repair",
                {"host": "codex"},
                token="forged-token",
            )
            self.assertEqual(code_wrong, 403)

            # 3b. Directory picker API enforces CSRF and returns chosen folder path
            code_pick_unauth, _ = self._http_post(
                handle.base_url + "/api/pick-directory",
                {"initial_dir": str(self.sandbox)},
                token=None,
            )
            self.assertEqual(code_pick_unauth, 403)
            code_pick, pick_body = self._http_post(
                handle.base_url + "/api/pick-directory",
                {"initial_dir": str(self.sandbox)},
                token=handle.csrf_token,
            )
            self.assertEqual(code_pick, 200)
            self.assertTrue(pick_body.get("passed"))
            self.assertEqual(pick_body.get("path"), str(self.fake_vault))
            self.assertEqual(len(picked_calls), 1)

            code_list, list_body = self._http_post(
                handle.base_url + "/api/list-directories",
                {"path": str(self.sandbox)},
                token=handle.csrf_token,
            )
            self.assertEqual(code_list, 200)
            self.assertTrue(list_body.get("passed"))
            self.assertIsInstance(list_body.get("directories"), list)
            code_rep, rep_body = self._http_post(
                handle.base_url + "/api/doctor/repair",
                {"host": "codex"},
                token=handle.csrf_token,
            )
            self.assertEqual(code_rep, 200)
            self.assertTrue(rep_body.get("passed"))

            # 5. Authenticated POST /api/telemetry/configure-sink seals Langfuse env_block (CUID pk) with zero raw leak
            self.assertIn("env-langfuse", html_body)
            self.assertIn("installLangfuseSkill", html_body)
            code_sink, sink_body = self._http_post(
                handle.base_url + "/api/telemetry/configure-sink",
                {
                    "sink": "langfuse",
                    "env_block": (
                        'LANGFUSE_SECRET_KEY="sk-lf-web-secret-9999"\n'
                        'LANGFUSE_PUBLIC_KEY="cmx0000000000unitpublic01"\n'
                        'LANGFUSE_BASE_URL="https://us.cloud.langfuse.com"\n'
                    ),
                },
                token=handle.csrf_token,
            )
            self.assertEqual(code_sink, 200)
            self.assertTrue(sink_body.get("passed"))

            # 5b. One-click Official Langfuse Skill install endpoint installs langfuse skill across hosts
            code_lf_skill, lf_skill_body = self._http_post(
                handle.base_url + "/api/telemetry/install-langfuse-skill",
                {"hosts": ["antigravity", "codex"]},
                token=handle.csrf_token,
            )
            self.assertEqual(code_lf_skill, 200)
            self.assertTrue(lf_skill_body.get("passed"), lf_skill_body)

            _, after_state_raw = self._http_get(handle.base_url + "/api/state")
            self.assertIn("SEALED cmx000..01", after_state_raw)
            self.assertNotIn("sk-lf-web-secret-9999", after_state_raw)
            after_state_obj = json.loads(after_state_raw)
            self.assertTrue(after_state_obj["telemetry"]["companion_skills"]["langfuse"]["installed"])

            # 5c. POST /api/skills/toggle turns skills off and back on via the 1st-tab Skills API
            code_tog_off, tog_off_body = self._http_post(
                handle.base_url + "/api/skills/toggle",
                {"skill": "manage-vault", "enabled": False},
                token=handle.csrf_token,
            )
            self.assertEqual(code_tog_off, 200)
            self.assertTrue(tog_off_body.get("passed"), tog_off_body)
            self.assertFalse((self.fake_home / ".codex" / "plugins" / "agent-skills" / "skills" / "manage-vault").exists())

            code_tog_on, tog_on_body = self._http_post(
                handle.base_url + "/api/skills/toggle",
                {"skill": "manage-vault", "enabled": True},
                token=handle.csrf_token,
            )
            self.assertEqual(code_tog_on, 200)
            self.assertTrue(tog_on_body.get("passed"), tog_on_body)
            self.assertTrue((self.fake_home / ".codex" / "plugins" / "agent-skills" / "skills" / "manage-vault" / "SKILL.md").is_file())

            # 6. Authenticated POST /api/setup/apply configures vault + voice profile atomically
            code_set, set_body = self._http_post(
                handle.base_url + "/api/setup/apply",
                {
                    "vault_root": str(self.fake_vault),
                    "voice_scope": "global",
                    "install_scope": "global",
                    "selected_hosts": ["codex"],
                    "telemetry_enabled": True,
                },
                token=handle.csrf_token,
            )
            self.assertEqual(code_set, 200)
            self.assertTrue(set_body.get("passed"))
            self.assertTrue((self.fake_vault / "inbox").is_dir())
            self.assertFalse((self.fake_vault / ".nyssa-ai").exists())
            self.assertTrue((self.fake_home / ".nyssa-ai" / "agent-skills" / "writing-voice" / "VOICE.md").is_file())
        finally:
            handle.close()

    def test_headless_json_viewmodels_remain_deterministic_without_web_server(self) -> None:
        plan = build_setup_plan(
            user_home=self.fake_home,
            repo_root=REPOSITORY,
            vault_root=self.fake_vault,
            selected_hosts=("claude-code", "codex"),
        )
        self.assertFalse(self.fake_vault.exists())
        self.assertIn("planned_actions", plan)

        applied = apply_setup_plan(
            user_home=self.fake_home,
            repo_root=REPOSITORY,
            vault_root=self.fake_vault,
            selected_hosts=("codex",),
        )
        self.assertTrue(applied["passed"])
        vm = build_doctor_viewmodel(repo_root=REPOSITORY, user_home=self.fake_home, vault_root=self.fake_vault)
        self.assertEqual(vm["overall_status"], "OK")
        _ = repair_host_drift

    def test_chat_ui_defaults_on_linux_and_offers_web_ui_option(self) -> None:
        import contextlib
        import io

        linux_pref = resolve_config_ui_preference(platform_name="linux", env={})
        self.assertTrue(linux_pref["is_linux"])
        self.assertEqual(linux_pref["default_ui"], "chat")
        self.assertTrue(linux_pref["offer_web_ui"])
        self.assertFalse(linux_pref["has_gui_display"])

        win_pref = resolve_config_ui_preference(platform_name="win32")
        self.assertFalse(win_pref["is_linux"])
        self.assertEqual(win_pref["default_ui"], "web")
        self.assertTrue(win_pref["offer_chat_ui"])

        snap = build_chat_ui_snapshot(
            user_home=self.fake_home,
            repo_root=REPOSITORY,
            vault_root=self.fake_vault,
            platform_name="linux",
            env={},
        )
        self.assertEqual(snap["ui_mode"]["default_ui"], "chat")  # type: ignore[index]
        md = render_chat_ui_markdown(snap)
        self.assertIn("Linux", md)
        self.assertIn("Web", md)
        self.assertIn("Skills", md)
        self.assertIn("Guided Setup", md)
        self.assertIn("Telemetry", md)

        # Running `apm.py setup` on Linux without --web defaults to Chat UI immediately without blocking on a browser
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = apm_cli_main(
                [
                    "setup",
                    "--user-home",
                    str(self.fake_home),
                    "--repo-root",
                    str(REPOSITORY),
                    "--platform",
                    "linux",
                ]
            )
        self.assertEqual(rc, 0)
        out_txt = buf.getvalue()
        self.assertIn("Chat UI", out_txt)
        self.assertIn("--web", out_txt)


if __name__ == "__main__":
    unittest.main()
