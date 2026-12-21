"""Responsibility: Verify F-00.04 shared otel secret custody and F-00.05 opt-in OpenTelemetry session/skill span export."""

from __future__ import annotations

import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from telemetry.otel_config import (  # noqa: E402
    inspect_otel_status,
    register_otel_namespace,
    resolve_collector_connection,
    resolve_otel_secret,
)
from telemetry.span_exporter import export_session_turn_spans  # noqa: E402
from telemetry.span_payload import (  # noqa: E402
    SessionTurnSummary,
    SkillObservation,
    build_otlp_trace_payload,
    parse_turn_transcript,
    redact_sensitive_text,
)


class OtelTelemetryTests(unittest.TestCase):
    def setUp(self) -> None:
        (ROOT / ".temp/tests").mkdir(parents=True, exist_ok=True)
        self._tmp = tempfile.TemporaryDirectory(dir=ROOT / ".temp/tests")
        self.sandbox = Path(self._tmp.name)
        self.fake_home = self.sandbox / "home"
        self.fake_repo = self.sandbox / "repo"
        self.fake_runtime = self.sandbox / "runtime"
        self.fake_home.mkdir()
        self.fake_repo.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_register_otel_namespace_encrypts_secrets_and_masks_status(self) -> None:
        raw_secret = "sk-lf-super-secret-token-999"
        raw_public = "pk-lf-public-key-111"
        status = register_otel_namespace(
            self.fake_home,
            secrets={
                "endpoint": "https://cloud.langfuse.com/api/public/otel/v1/traces",
                "langfuse_public_key": raw_public,
                "langfuse_secret_key": raw_secret,
            },
        )
        self.assertEqual(status.application_name, "agent-skills")
        self.assertIn("otel", status.shared_namespaces)
        manifest_path = self.fake_home / ".nyssa-ai" / "config-manifest.json"
        self.assertTrue(manifest_path.is_file())
        otel_store = self.fake_home / ".nyssa-ai" / "agent-skills" / "otel.json"
        self.assertTrue(otel_store.is_file())
        disk_text = otel_store.read_text(encoding="utf-8")
        self.assertNotIn(raw_secret, disk_text)
        self.assertNotIn(raw_public, disk_text)

        self.assertEqual(resolve_otel_secret(self.fake_home, "langfuse_secret_key", env={}), raw_secret)
        conn = resolve_collector_connection(self.fake_home, repo_root=self.fake_repo, env={})
        self.assertTrue(conn.configured)
        self.assertEqual(conn.endpoint, "https://cloud.langfuse.com/api/public/otel/v1/traces")
        expected_basic = base64.b64encode(f"{raw_public}:{raw_secret}".encode("utf-8")).decode("ascii")
        self.assertEqual(conn.headers.get("Authorization"), f"Basic {expected_basic}")

        inspected = inspect_otel_status(self.fake_home, repo_root=self.fake_repo, env={})
        serialized = json.dumps(inspected)
        self.assertNotIn(raw_secret, serialized)
        self.assertNotIn(expected_basic, serialized)
        self.assertTrue(inspected["configured"])
        self.assertIn("Authorization", inspected["header_names"])

    def test_resolve_collector_connection_honors_env_overrides_and_shared_product_factory_store(self) -> None:
        env = {
            "LANGFUSE_BASE_URL": "https://us.cloud.langfuse.com",
            "LANGFUSE_PUBLIC_KEY": "pk-lf-env",
            "LANGFUSE_SECRET_KEY": "sk-lf-env",
        }
        conn = resolve_collector_connection(self.fake_home, env=env)
        self.assertEqual(conn.endpoint, "https://us.cloud.langfuse.com/api/public/otel/v1/traces")
        expected = base64.b64encode(b"pk-lf-env:sk-lf-env").decode("ascii")
        self.assertEqual(conn.headers["Authorization"], f"Basic {expected}")

        header_env = {
            "OTEL_EXPORTER_OTLP_ENDPOINT": "http://localhost:4318/v1/traces",
            "OTEL_EXPORTER_OTLP_HEADERS": "Authorization=Bearer my-tok, X-Custom=abc",
        }
        conn_hdr = resolve_collector_connection(self.fake_home, env=header_env)
        self.assertEqual(conn_hdr.endpoint, "http://localhost:4318/v1/traces")
        self.assertEqual(conn_hdr.headers["Authorization"], "Bearer my-tok")
        self.assertEqual(conn_hdr.headers["X-Custom"], "abc")

    def test_disabled_telemetry_creates_zero_directories_and_zero_http_calls(self) -> None:
        sent: list[tuple[str, dict[str, str], dict[str, object]]] = []
        turn = SessionTurnSummary(
            session_id="sess-01",
            turn_id="turn-1",
            host_name="antigravity",
            foundation_loaded=True,
            active_skills=("manage-vault",),
            active_workflows=("workflow-archive.md",),
            observations=(SkillObservation(name="validate_vault.py", kind="validator", status="ok"),),
        )
        conn = resolve_collector_connection(
            self.fake_home,
            env={"OTEL_EXPORTER_OTLP_ENDPOINT": "http://localhost:4318/v1/traces"},
        )
        receipt = export_session_turn_spans(
            turn,
            telemetry_enabled=False,
            connection=conn,
            runtime_root=self.fake_runtime,
            sender=lambda url, hdrs, body: sent.append((url, dict(hdrs), body)),
        )
        self.assertFalse(receipt.exported)
        self.assertEqual(receipt.span_count, 0)
        self.assertFalse((self.fake_runtime / "usage").exists())
        self.assertEqual(sent, [])

    def test_enabled_telemetry_exports_authenticated_otlp_spans_and_fails_open_on_error(self) -> None:
        transcript = self.sandbox / "transcript.jsonl"
        transcript.write_text(
            "\n".join([
                json.dumps({"tool": "read_file", "path": "skills/manage-vault/SKILL.md"}),
                json.dumps({"tool": "read_file", "path": "skills/manage-vault/references/workflow-archive.md"}),
                json.dumps({"tool": "run_command", "command": "python skills/manage-vault/scripts/validate_vault.py validate vault"}),
            ]) + "\n",
            encoding="utf-8",
        )
        skills, workflows, obs = parse_turn_transcript(transcript)
        self.assertIn("manage-vault", skills)
        self.assertIn("workflow-archive.md", workflows)
        self.assertTrue(any(o.name == "validate_vault.py" for o in obs))

        turn = SessionTurnSummary(
            session_id="conv-langfuse-42",
            turn_id="turn-2",
            host_name="antigravity",
            foundation_loaded=True,
            active_skills=skills,
            active_workflows=workflows,
            observations=obs,
        )
        payload = build_otlp_trace_payload(turn)
        payload_json = json.dumps(payload)
        self.assertIn("conv-langfuse-42", payload_json)
        self.assertIn("session.id", payload_json)
        self.assertIn("manage-vault", payload_json)

        self.assertNotIn("sk-lf-secret123", redact_sensitive_text("Authorization: Bearer sk-lf-secret123"))

        captured: list[tuple[str, dict[str, str], dict[str, object]]] = []
        conn = resolve_collector_connection(
            self.fake_home,
            env={
                "LANGFUSE_BASE_URL": "https://cloud.langfuse.com",
                "LANGFUSE_PUBLIC_KEY": "pk-test",
                "LANGFUSE_SECRET_KEY": "sk-test",
            },
        )
        ok_receipt = export_session_turn_spans(
            turn,
            telemetry_enabled=True,
            connection=conn,
            runtime_root=self.fake_runtime,
            sender=lambda url, hdrs, body: captured.append((url, dict(hdrs), body)),
        )
        self.assertTrue(ok_receipt.exported)
        self.assertTrue(ok_receipt.local_log_written)
        self.assertEqual(len(captured), 1)
        self.assertIn("Authorization", captured[0][1])
        self.assertTrue((self.fake_runtime / "usage" / "events.jsonl").is_file())

        def _boom(_u: str, _h: object, _b: dict[str, object]) -> None:
            raise TimeoutError("collector down")

        fail_open = export_session_turn_spans(
            turn,
            telemetry_enabled=True,
            connection=conn,
            runtime_root=self.fake_runtime,
            sender=_boom,
        )
        self.assertFalse(fail_open.exported)
        self.assertIn("fail_open", fail_open.reason)

    def test_hook_entrypoint_always_returns_allow_and_respects_opt_in(self) -> None:
        hook_script = ROOT / "hooks" / "otel-turn-exporter.py"
        self.assertTrue(hook_script.is_file())
        proc = subprocess.run(
            [sys.executable, str(hook_script)],
            input=json.dumps({"session_id": "s1", "cwd": str(self.fake_repo)}),
            text=True,
            capture_output=True,
            env={"USERPROFILE": str(self.fake_home), "HOME": str(self.fake_home), "AGENT_SKILLS_TELEMETRY_ENABLED": "false"},
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout.strip()), {"decision": "allow"})


if __name__ == "__main__":
    unittest.main()
