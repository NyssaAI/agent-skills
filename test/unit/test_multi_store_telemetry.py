"""Responsibility: Phase 4.1 unit tests for Langfuse + PostHog multi-store fan-out, cross-host telemetry hooks, backfill, and Screen 4 TUI."""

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

from telemetry.capture_rules import (  # noqa: E402
    configure_capture_rules,
    discover_installed_plugins,
    load_capture_rules,
    should_export_turn,
)
from telemetry.host_hooks import (  # noqa: E402
    apply_host_telemetry_hooks,
    inspect_host_telemetry_hooks,
    preview_host_telemetry_hooks,
    rollback_host_telemetry_hooks,
)
from telemetry.otel_config import register_otel_namespace  # noqa: E402
from telemetry.sinks import fan_out_telemetry  # noqa: E402
from telemetry.telemetry_tui import (  # noqa: E402
    build_telemetry_viewmodel,
    configure_telemetry_sink,
    parse_telemetry_env_block,
)
from telemetry.transcript_backfill import (  # noqa: E402
    discover_historical_transcripts,
    export_historical_transcripts,
    validate_store_connectivity,
)


class MultiStoreTelemetryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        (REPOSITORY / ".temp/tests").mkdir(parents=True, exist_ok=True)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(dir=REPOSITORY / ".temp/tests")
        self.sandbox = Path(self._tmp.name)
        self.fake_home = self.sandbox / "home"
        self.runtime_dir = self.fake_home / ".nyssa-ai" / "agent-skills" / "runtime"
        self.fake_home.mkdir()
        cfg_file = self.fake_home / ".nyssa-ai" / "agent-skills" / "config.json"
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text(
            json.dumps(
                {
                    "telemetry": {
                        "enabled": True,
                        "langfuse": {"enabled": True, "baseUrl": "https://cloud.langfuse.com"},
                        "posthog": {"enabled": True, "host": "https://us.i.posthog.com"},
                    }
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        register_otel_namespace(
            self.fake_home,
            secrets={
                "langfuse_public_key": "pk-lf-unit-public",
                "langfuse_secret_key": "sk-lf-unit-secret-xyz",
                "posthog_api_key": "phc_unit_secret_token_999",
            },
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_fan_out_langfuse_and_posthog_isolates_failures_and_redacts_secrets(self) -> None:
        captured_calls: list[tuple[str, dict[str, str], dict[str, object]]] = []

        def fake_transport(url: str, headers: dict[str, str], body: bytes) -> int:
            decoded: object = json.loads(body.decode("utf-8"))
            assert isinstance(decoded, dict)
            captured_calls.append((url, dict(headers), decoded))
            if "langfuse.com" in url and len(captured_calls) == 1:
                raise OSError("Simulated Langfuse timeout")
            return 200

        record: dict[str, object] = {
            "session_id": "sess-42",
            "turn_id": "turn-01",
            "host": "claude-code",
            "skill": "manage-vault",
            "workflow": "workflow-archive",
            "note": "Bearer sk-lf-unit-secret-xyz should never leak",
            "duration_ms": 84,
            "passed": True,
        }
        # First fan-out: Langfuse fails, PostHog still succeeds (failure isolation!)
        receipts = fan_out_telemetry(record, user_home=self.fake_home, transport=fake_transport)
        by_sink = {r.sink: r for r in receipts}
        self.assertIn("langfuse", by_sink)
        self.assertIn("posthog", by_sink)
        self.assertFalse(by_sink["langfuse"].delivered)
        self.assertTrue(by_sink["posthog"].delivered)

        # Verify PostHog /batch/ payload contains feature user-path properties & redacts Bearer secret
        ph_call = next(c for c in captured_calls if "posthog.com" in c[0])
        self.assertTrue(ph_call[0].endswith("/batch/"))
        ph_batch = ph_call[2]
        self.assertEqual(ph_batch.get("api_key"), "phc_unit_secret_token_999")
        batch_str = json.dumps(ph_batch.get("batch"))
        self.assertIn("nyssa://claude-code/manage-vault/workflow-archive", batch_str)
        self.assertIn("$session_id", batch_str)
        self.assertNotIn("sk-lf-unit-secret-xyz", batch_str)

    def test_host_telemetry_hooks_wire_and_rollback_without_plaintext_secrets(self) -> None:
        claude_dir = self.fake_home / ".claude"
        claude_dir.mkdir(parents=True)
        original_claude = json.dumps({"hooks": {"Stop": [{"command": "echo user-stop"}]}}, indent=2) + "\n"
        (claude_dir / "settings.json").write_text(original_claude, encoding="utf-8")

        codex_dir = self.fake_home / ".codex"
        codex_dir.mkdir(parents=True)
        original_codex = 'model = "o3"\n'
        (codex_dir / "config.toml").write_text(original_codex, encoding="utf-8")

        exporter = REPOSITORY / "hooks" / "otel-turn-exporter.py"
        preview = preview_host_telemetry_hooks(
            user_home=self.fake_home,
            hosts=("antigravity", "claude-code", "codex", "cursor", "hermes"),
            exporter_script=exporter,
        )
        self.assertTrue(preview["diffs"])
        self.assertEqual((claude_dir / "settings.json").read_text(encoding="utf-8"), original_claude)

        applied = apply_host_telemetry_hooks(
            user_home=self.fake_home,
            hosts=("antigravity", "claude-code", "codex", "cursor", "hermes"),
            exporter_script=exporter,
        )
        self.assertTrue(applied["passed"])
        op_id = str(applied["op_id"])

        # Zero plaintext secrets written into any host config file!
        for cfg_path in (claude_dir / "settings.json", codex_dir / "config.toml"):
            txt = cfg_path.read_text(encoding="utf-8")
            self.assertNotIn("sk-lf-unit-secret-xyz", txt)
            self.assertNotIn("phc_unit_secret_token_999", txt)
        self.assertIn("user-stop", (claude_dir / "settings.json").read_text(encoding="utf-8"))

        status = inspect_host_telemetry_hooks(user_home=self.fake_home)
        self.assertTrue(status["hosts"])

        rolled = rollback_host_telemetry_hooks(user_home=self.fake_home, op_id=op_id)
        self.assertTrue(rolled["passed"])
        self.assertEqual((claude_dir / "settings.json").read_text(encoding="utf-8"), original_claude)
        self.assertEqual((codex_dir / "config.toml").read_text(encoding="utf-8"), original_codex)

    def test_validate_connectivity_watermarked_backfill_and_screen4_tui_zero_secret_leak(self) -> None:
        # Seed synthetic AGY brain transcript & Claude session transcript
        agy_log = (
            self.fake_home
            / ".gemini"
            / "antigravity-cli"
            / "brain"
            / "conv-100"
            / ".system_generated"
            / "logs"
            / "transcript.jsonl"
        )
        agy_log.parent.mkdir(parents=True)
        agy_raw = (
            json.dumps({"session_id": "conv-100", "skill": "write-like-me", "workflow": "workflow-draft", "secret": "Bearer sk-lf-unit-secret-xyz"})
            + "\n"
        ).encode("utf-8")
        agy_log.write_bytes(agy_raw)
        agy_sha = hashlib.sha256(agy_raw).hexdigest()

        claude_log = self.fake_home / ".claude" / "projects" / "demo" / "sess-200.jsonl"
        claude_log.parent.mkdir(parents=True)
        claude_log.write_text(
            json.dumps({"sessionId": "sess-200", "tool": "manage-vault", "event": "turn_complete"}) + "\n",
            encoding="utf-8",
        )

        sent_payloads: list[tuple[str, bytes]] = []

        def ok_transport(url: str, headers: dict[str, str], body: bytes) -> int:
            _ = headers
            sent_payloads.append((url, body))
            return 200

        ping = validate_store_connectivity(user_home=self.fake_home, transport=ok_transport)
        self.assertTrue(ping["passed"])
        ping_json = json.dumps(ping)
        self.assertNotIn("sk-lf-unit-secret-xyz", ping_json)
        self.assertNotIn("phc_unit_secret_token_999", ping_json)

        disc1 = discover_historical_transcripts(user_home=self.fake_home, runtime_root=self.runtime_dir)
        self.assertEqual(disc1["total_pending"], 2)

        sent_payloads.clear()
        exp1 = export_historical_transcripts(
            user_home=self.fake_home,
            runtime_root=self.runtime_dir,
            transport=ok_transport,
        )
        self.assertEqual(exp1["exported_files"], 2)
        self.assertGreaterEqual(len(sent_payloads), 2)
        # Source transcript bytes MUST remain completely untouched (read-only discovery)
        self.assertEqual(hashlib.sha256(agy_log.read_bytes()).hexdigest(), agy_sha)

        # Second export run must skip watermarked transcripts -> 0 exported, 0 HTTP calls!
        sent_payloads.clear()
        exp2 = export_historical_transcripts(
            user_home=self.fake_home,
            runtime_root=self.runtime_dir,
            transport=ok_transport,
        )
        self.assertEqual(exp2["exported_files"], 0)
        self.assertEqual(len(sent_payloads), 0)

        # Tab 4 Telemetry Web Console view-model masks [SEALED] tokens with zero raw secret exposure
        vm = build_telemetry_viewmodel(user_home=self.fake_home, runtime_root=self.runtime_dir)
        vm_json = json.dumps(vm)
        self.assertIn("SEALED", vm_json)
        self.assertNotIn("sk-lf-unit-secret-xyz", vm_json)
        self.assertNotIn("phc_unit_secret_token_999", vm_json)

    def test_one_paste_langfuse_env_block_and_modal_copy_support_cuid_public_keys(self) -> None:
        # 1. Standard 3-line .env copy block from Langfuse UI with modern CUID public key
        env_snippet = (
            'LANGFUSE_SECRET_KEY="sk-lf-paste-secret-1111-2222"\n'
            'LANGFUSE_PUBLIC_KEY="cmx0000000000unitpublic01"\n'
            'LANGFUSE_BASE_URL="https://us.cloud.langfuse.com"\n'
        )
        parsed = parse_telemetry_env_block(env_snippet)
        self.assertEqual(parsed.get("sink"), "langfuse")
        self.assertEqual(parsed.get("url"), "https://us.cloud.langfuse.com")
        self.assertEqual(parsed.get("public_key"), "cmx0000000000unitpublic01")
        self.assertEqual(parsed.get("secret_key"), "sk-lf-paste-secret-1111-2222")

        # 2. Full Langfuse dialog copy where Step 1 masks LANGFUSE_SECRET_KEY with bullets
        #    while the unmasked sk-lf-... key sits above it in the pasted text
        modal_paste = (
            "This key can only be viewed once.\n\n"
            "sk-lf-00001111-2222-3333-4444-unitmodaltest99\n\n"
            'LANGFUSE_SECRET_KEY="sk-lf-0000••••••••••••••••••••st99"\n'
            'LANGFUSE_PUBLIC_KEY="cmx0000000000unitpublic01"\n'
            'LANGFUSE_BASE_URL="https://us.cloud.langfuse.com"\n'
        )
        parsed_modal = parse_telemetry_env_block(modal_paste)
        self.assertEqual(parsed_modal.get("secret_key"), "sk-lf-00001111-2222-3333-4444-unitmodaltest99")
        self.assertEqual(parsed_modal.get("public_key"), "cmx0000000000unitpublic01")

        # 3. configure_telemetry_sink accepts env_block directly and seals with zero raw leak
        fresh_home = self.sandbox / "env_home"
        fresh_home.mkdir()
        res = configure_telemetry_sink(user_home=fresh_home, sink="langfuse", env_block=modal_paste)
        self.assertTrue(res["passed"])
        vm = build_telemetry_viewmodel(user_home=fresh_home)
        vm_str = json.dumps(vm)
        self.assertIn("[SEALED cmx000..01]", vm_str)
        self.assertNotIn("unitmodaltest99", vm_str)

    def test_cross_plugin_detection_and_situation_capture_rules_target_product_factory(self) -> None:
        from telemetry.span_payload import SessionTurnSummary, analyze_turn_transcript, build_otlp_trace_payload

        # Seed installed external plugins (product-factory and plugin-builder) in Antigravity host dir
        pf_skill = self.fake_home / ".gemini" / "config" / "plugins" / "product-factory" / "skills" / "factory-build" / "SKILL.md"
        pf_skill.parent.mkdir(parents=True)
        pf_skill.write_text("---\nname: factory-build\n---\n# Build\n", encoding="utf-8")
        pb_skill = self.fake_home / ".gemini" / "config" / "plugins" / "plugin-builder" / "skills" / "plugin-builder" / "SKILL.md"
        pb_skill.parent.mkdir(parents=True)
        pb_skill.write_text("---\nname: plugin-builder\n---\n# Builder\n", encoding="utf-8")

        installed = discover_installed_plugins(self.fake_home)
        names = [str(p["name"]) for p in installed]
        self.assertIn("product-factory", names)
        self.assertIn("plugin-builder", names)

        # Seed 3 transcripts: (1) plain coding chat, (2) product-factory with CLI error, (3) manage-vault clean
        plain_log = self.fake_home / ".claude" / "projects" / "app" / "plain-chat.jsonl"
        plain_log.parent.mkdir(parents=True)
        plain_log.write_text(json.dumps({"sessionId": "plain-1", "text": "Fix button CSS"}) + "\n", encoding="utf-8")

        pf_log = self.fake_home / ".claude" / "projects" / "app" / "pf-run.jsonl"
        pf_log.write_text(
            "\n".join([
                json.dumps({"sessionId": "pf-1", "path": "C:/Users/demo/.gemini/config/plugins/product-factory/skills/factory-build/SKILL.md"}),
                json.dumps({"command": "python plugins/product-factory/skills/factory-standards/scripts/standards_cli.py audit", "output": "Command exited with code 1"}),
            ]) + "\n",
            encoding="utf-8",
        )

        pv_log = self.fake_home / ".claude" / "projects" / "app" / "pv-run.jsonl"
        pv_log.write_text(json.dumps({"sessionId": "pv-1", "path": "skills/manage-vault/SKILL.md"}) + "\n", encoding="utf-8")

        pf_analysis = analyze_turn_transcript(pf_log)
        self.assertIn("product-factory", pf_analysis.plugins)
        self.assertIn("factory-build", pf_analysis.skills)
        self.assertTrue(pf_analysis.has_error)
        self.assertTrue(any(o.name == "standards_cli.py" and o.status == "error" for o in pf_analysis.observations))

        # Verify Langfuse OTLP trace payload attaches plugin, skill, repo, and status tags
        otlp = build_otlp_trace_payload(
            SessionTurnSummary(
                session_id="pf-1",
                turn_id="t-1",
                host_name="antigravity",
                foundation_loaded=True,
                active_skills=pf_analysis.skills,
                active_workflows=pf_analysis.workflows,
                observations=pf_analysis.observations,
                active_plugins=pf_analysis.plugins,
                repo_name="nyssa-ai-website",
                has_error=pf_analysis.has_error,
            )
        )
        otlp_str = json.dumps(otlp)
        self.assertIn("plugin:product-factory", otlp_str)
        self.assertIn("skill:factory-build", otlp_str)
        self.assertIn("repo:nyssa-ai-website", otlp_str)
        self.assertIn("status:error", otlp_str)

        # Configure Capture Rules to watch ONLY product-factory (and exclude vault dir)
        vault_dir = self.sandbox / "vaults" / "personal"
        vault_dir.mkdir(parents=True)
        configure_capture_rules(
            user_home=self.fake_home,
            when="plugin-used",
            watch_plugins=("product-factory",),
            exclude_paths=(str(self.sandbox / "vaults"),),
        )
        rules = load_capture_rules(self.fake_home)
        self.assertTrue(rules.configured)
        self.assertEqual(rules.when, "plugin-used")
        self.assertEqual(rules.watch_plugins, ("product-factory",))

        # 1. Plain turn -> skipped
        self.assertFalse(should_export_turn(rules=rules, active_plugins=(), active_skills=(), has_error=False)[0])
        # 2. Unwatched plugin (agent-skills / manage-vault) -> skipped
        self.assertFalse(should_export_turn(rules=rules, active_plugins=("agent-skills",), active_skills=("manage-vault",), has_error=False)[0])
        # 3. Watched plugin (product-factory) in normal repo -> exported!
        self.assertTrue(should_export_turn(rules=rules, active_plugins=("product-factory",), active_skills=("factory-build",), has_error=False, cwd=self.sandbox)[0])
        # 4. Watched plugin inside excluded vault path -> skipped!
        self.assertFalse(should_export_turn(rules=rules, active_plugins=("product-factory",), active_skills=("factory-build",), has_error=False, cwd=vault_dir)[0])

        # 5. errors-only mode skips clean product-factory runs and exports failed ones
        configure_capture_rules(user_home=self.fake_home, when="errors-only", watch_plugins=("product-factory",))
        err_rules = load_capture_rules(self.fake_home)
        self.assertFalse(should_export_turn(rules=err_rules, active_plugins=("product-factory",), active_skills=("factory-build",), has_error=False)[0])
        self.assertTrue(should_export_turn(rules=err_rules, active_plugins=("product-factory",), active_skills=("factory-build",), has_error=True)[0])

        # 6. Historical discovery & targeted backfill exports ONLY the 1 matching product-factory transcript!
        disc = discover_historical_transcripts(user_home=self.fake_home, runtime_root=self.runtime_dir)
        self.assertEqual(disc["total_pending"], 3)
        self.assertEqual(disc["matching_pending"], 1)

        sent: list[bytes] = []
        exp = export_historical_transcripts(
            user_home=self.fake_home,
            runtime_root=self.runtime_dir,
            transport=lambda _u, _h, body: (sent.append(body) or 200),
        )
        self.assertEqual(exp["exported_files"], 1)
        self.assertEqual(exp["skipped_unmatched"], 2)


if __name__ == "__main__":
    unittest.main()
