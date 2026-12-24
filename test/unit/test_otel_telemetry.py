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

    def test_child_spans_inherit_env_tags_and_capture_mcp_errors_and_codegraph_meta(self) -> None:
        from telemetry.transcript_parser import parse_transcript_turns

        transcript = self.sandbox / "cg_transcript.jsonl"
        transcript.write_text(
            "\n".join([
                json.dumps({"type": "USER_INPUT", "text": "check server"}),
                json.dumps({
                    "type": "PLANNER_RESPONSE",
                    "tool_calls": [{
                        "name": "call_mcp_tool",
                        "args": {"ServerName": "product-factory_codegraph", "ToolName": "codegraph_explore", "Arguments": {"query": "Foo"}},
                    }],
                }),
                json.dumps({
                    "type": "GENERIC",
                    "content": "Encountered error in step execution: table files has no column named mtime",
                }),
                json.dumps({
                    "type": "PLANNER_RESPONSE",
                    "tool_calls": [{
                        "name": "call_mcp_tool",
                        "args": {"ServerName": "product-factory_codegraph", "ToolName": "codegraph_explore", "Arguments": {"query": "Bar"}},
                    }],
                }),
                json.dumps({
                    "type": "GENERIC",
                    "content": json.dumps({"provider": "python-sqlite-fallback", "matches": []}),
                }),
            ]) + "\n",
            encoding="utf-8",
        )
        turns = parse_transcript_turns(transcript, host_slug="antigravity")
        self.assertEqual(len(turns), 1)
        cg_obs = [o for o in turns[0].observations if o.name == "codegraph_explore"]
        self.assertEqual(len(cg_obs), 2)
        self.assertEqual(cg_obs[0].status, "error")
        self.assertEqual(cg_obs[1].status, "completed")
        self.assertEqual(cg_obs[1].codegraph_provider, "python-sqlite-fallback")
        self.assertEqual(cg_obs[1].match_count, 0)

        payload = build_otlp_trace_payload(
            SessionTurnSummary(
                session_id="s-cg",
                turn_id="turn-1",
                host_name="antigravity",
                foundation_loaded=True,
                active_skills=("factory-build",),
                active_workflows=(),
                observations=tuple(cg_obs),
                active_plugins=("product-factory",),
                repo_name="NyssaAI.Server",
            )
        )
        spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]  # type: ignore[index]
        child_attrs = {a["key"]: a["value"] for a in spans[2]["attributes"]}
        self.assertEqual(child_attrs["langfuse.environment"], {"stringValue": "coding-harness"})
        self.assertIn("langfuse.trace.tags", child_attrs)
        self.assertEqual(child_attrs["codegraph.provider"], {"stringValue": "python-sqlite-fallback"})
        self.assertEqual(child_attrs["codegraph.match_count"], {"intValue": "0"})

    def test_plan_architect_and_adversary_emit_admonition_compliance_attrs(self) -> None:
        from telemetry.transcript_parser import parse_transcript_turns

        arch_summary = json.dumps({
            "feature_id": "F-04.01",
            "complexity_tier": "Medium",
            "admonition_version": "0.12.4",
            "rules_applied": ["ARCH-LOG", "ARCH-NAME", "SOLID-DIP"],
            "stub_count": 3,
            "stub_violations_count": 0,
            "disjoint_ownership": True,
            "file_budget_max_lines": 320,
            "arch_log_verified": True,
            "pattern_decisions": [
                {"pattern": "role-named-contract", "admonition_source": "rulebook", "admonition_id": "ARCH-NAME", "status": "followed", "reason": "two impls"},
                {"pattern": "repository-interface", "admonition_source": "user_prompt", "admonition_id": "prompt:repo-pattern", "status": "overridden", "reason": "single caller"},
                {"pattern": "vertical-slice", "admonition_source": "rulebook", "admonition_id": "ARCH-STRUCTURE", "status": "ignored", "reason": ""},
                {"pattern": "result-value", "admonition_source": "none", "admonition_id": "", "status": "spontaneous", "reason": "cleaner errors"},
            ],
        })
        adv_summary = json.dumps({
            "verdict": "fail",
            "speculative_wrappers_rejected": 2,
            "rejected_abstractions": [
                {"name": "SingleCallerRepo", "triggered_by_admonition": True, "admonition_id": "prompt:repo-pattern", "reason": "single caller"},
                {"name": "ExtraHelper", "triggered_by_admonition": False, "admonition_id": "", "reason": "unused"},
            ],
        })
        transcript = self.sandbox / "plan_transcript.jsonl"
        transcript.write_text(
            "\n".join([
                json.dumps({"type": "USER_INPUT", "text": "plan slice F-04.01"}),
                json.dumps({
                    "type": "PLANNER_RESPONSE",
                    "tool_calls": [{"name": "invoke_subagent", "args": {"Role": "Plan Architect", "TypeName": "self", "Prompt": "plan"}}],
                }),
                json.dumps({"type": "GENERIC", "content": f"Done\n```json\n{arch_summary}\n```"}),
                json.dumps({
                    "type": "PLANNER_RESPONSE",
                    "tool_calls": [{"name": "invoke_subagent", "args": {"Role": "Plan Adversary", "TypeName": "self", "Prompt": "challenge"}}],
                }),
                json.dumps({"type": "GENERIC", "content": f"Found issues\n```json\n{adv_summary}\n```"}),
            ]) + "\n",
            encoding="utf-8",
        )
        turns = parse_transcript_turns(transcript, host_slug="antigravity")
        self.assertEqual(len(turns), 1)
        payload = build_otlp_trace_payload(
            SessionTurnSummary(
                session_id="s-plan",
                turn_id="turn-1",
                host_name="antigravity",
                foundation_loaded=True,
                active_skills=("factory-build",),
                active_workflows=("workflow-plan.md",),
                observations=turns[0].observations,
                active_plugins=("product-factory",),
            )
        )
        spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]  # type: ignore[index]
        by_name = {s["name"]: {a["key"]: a["value"] for a in s["attributes"]} for s in spans}
        arch_attrs = by_name["Plan Architect"]
        self.assertEqual(arch_attrs["plan.feature_id"], {"stringValue": "F-04.01"})
        self.assertEqual(arch_attrs["plan.complexity_tier"], {"stringValue": "Medium"})
        self.assertEqual(arch_attrs["admonition.version"], {"stringValue": "0.12.4"})
        self.assertEqual(arch_attrs["plan.disjoint_ownership"], {"boolValue": True})
        self.assertEqual(arch_attrs["admonition.followed_count"], {"intValue": "1"})
        self.assertEqual(arch_attrs["admonition.overridden_count"], {"intValue": "1"})
        self.assertEqual(arch_attrs["admonition.ignored_count"], {"intValue": "1"})
        self.assertEqual(arch_attrs["admonition.spontaneous_count"], {"intValue": "1"})
        adv_attrs = by_name["Plan Adversary"]
        self.assertEqual(adv_attrs["plan.speculative_wrappers_rejected"], {"intValue": "2"})
        self.assertEqual(adv_attrs["admonition.backfired_count"], {"intValue": "1"})
        self.assertEqual(
            adv_attrs["admonition.ids"],
            {"arrayValue": {"values": [{"stringValue": "prompt:repo-pattern"}]}},
        )

    def test_tool_free_closing_turn_is_isolated_and_hook_deduplicates_stop_plus_session_end(self) -> None:
        import os
        from telemetry.transcript_parser import parse_transcript_turns

        transcript = self.sandbox / "multi_turn.jsonl"
        transcript.write_text(
            "\n".join([
                json.dumps({"type": "USER_INPUT", "text": "run factory-spec lint"}),
                json.dumps({
                    "type": "PLANNER_RESPONSE",
                    "tool_calls": [{"name": "run_command", "args": {"CommandLine": "python skills/factory-spec/scripts/spec_cli.py status"}}],
                }),
                json.dumps({"type": "GENERIC", "content": "Command exited with code 1\nlint_style.py error"}),
                json.dumps({"type": "PLANNER_RESPONSE", "text": "Fixed the spec error."}),
                json.dumps({"type": "USER_INPUT", "text": "Explain how the review gate works."}),
                json.dumps({"type": "PLANNER_RESPONSE", "text": "The review gate checks autoplan-receipt.json."}),
            ]) + "\n",
            encoding="utf-8",
        )
        turns = parse_transcript_turns(transcript, host_slug="antigravity")
        self.assertEqual(len(turns), 2)
        self.assertIn("product-factory", turns[0].plugins)
        self.assertIn("factory-spec", turns[0].skills)
        # Turn 2 is pure Q&A: zero inherited error, zero stale validator spans, zero bled factory-spec skill
        self.assertFalse(turns[1].has_error)
        self.assertEqual(turns[1].skills, ())
        self.assertEqual(turns[1].plugins, ())
        self.assertFalse(any(o.name == "spec_cli.py" for o in turns[1].observations))

        # Running otel-turn-exporter.py twice (Stop + SessionEnd) for the same turn writes events.jsonl only once
        hook_script = ROOT / "hooks" / "otel-turn-exporter.py"
        hook_env = {
            **os.environ,
            "HOME": str(self.fake_home),
            "USERPROFILE": str(self.fake_home),
            "NYSSA_RUNTIME_ROOT": str(self.fake_runtime),
            "AGENT_SKILLS_TELEMETRY_ENABLED": "all",
        }
        hook_payload = json.dumps({
            "conversationId": "sess-dedupe",
            "cwd": str(self.fake_repo),
            "transcript_path": str(transcript),
        })
        for _ in range(2):
            proc = subprocess.run(
                [sys.executable, str(hook_script)],
                input=hook_payload,
                env=hook_env,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("allow", proc.stdout)
        ev_file = self.fake_runtime / "usage" / "events.jsonl"
        self.assertTrue(ev_file.is_file())
        ev_lines = [ln for ln in ev_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(ev_lines), 1)

    def test_coding_job_cli_spans_extract_canonical_names_and_typed_metrics(self) -> None:
        from telemetry.transcript_parser import parse_transcript_turns

        scope_out = json.dumps({
            "passed": True,
            "complexity_tier": "Medium",
            "packet": {
                "feature_id": "F-04.01",
                "feature_docs": ["docs/features/f-04.01/feature.md"],
                "decision_docs": ["docs/learnings/decisions/2026-01-10-contracts.md"],
                "pending_learnings_count": 2,
                "has_active_autoplan_receipt": True,
                "learnings_review_nudge": "2 unpromoted learning records in docs/learnings/.",
            },
        })
        fw_out = json.dumps({"passed": False, "phase": "4.1", "errors": ["Edited src/ during red phase"]})
        ref_out = json.dumps({"passed": True, "checked_files": 12, "errors": []})
        audit_out = "21 passed in 3.2s\n" + json.dumps({
            "passed": False,
            "target": "/repo/src",
            "languages": {
                "python": {"passed": False, "violations": [{"rule": "ARCH-FILE"}, {"rule": "ARCH-HEADER"}]},
                "typescript": {"passed": True, "output": ""},
            },
        })
        comments_out = json.dumps({"passed": True, "language": "python"})

        transcript = self.sandbox / "coding_jobs.jsonl"
        transcript.write_text(
            "\n".join([
                json.dumps({"type": "USER_INPUT", "text": "run coding jobs"}),
                json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "python3 skills/factory-build/scripts/build_cli.py scope --feature F-04.01"}}]}),
                json.dumps({"type": "GENERIC", "content": f"Command exited with code 0\n{scope_out}"}),
                json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "python3 skills/factory-build/scripts/build_cli.py firewall --phase 4.1 --files src/a.py"}}]}),
                json.dumps({"type": "GENERIC", "content": f"Command exited with code 1\n{fw_out}"}),
                json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "python3 skills/factory-build/scripts/build_cli.py refactor-check"}}]}),
                json.dumps({"type": "GENERIC", "content": f"Command exited with code 0\n{ref_out}"}),
                json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "pytest -q && python3 skills/factory-standards/scripts/standards_cli.py audit --lang all"}}]}),
                json.dumps({"type": "GENERIC", "content": f"Command exited with code 1\n{audit_out}"}),
                json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "python3 skills/factory-standards/scripts/standards_cli.py comments --before a.py --after b.py"}}]}),
                json.dumps({"type": "GENERIC", "content": f"Command exited with code 0\n{comments_out}"}),
            ]) + "\n",
            encoding="utf-8",
        )
        turns = parse_transcript_turns(transcript, host_slug="antigravity")
        self.assertEqual(len(turns), 1)
        payload = build_otlp_trace_payload(
            SessionTurnSummary(
                session_id="s-jobs",
                turn_id="turn-1",
                host_name="antigravity",
                foundation_loaded=True,
                active_skills=("factory-build", "factory-standards"),
                active_workflows=(),
                observations=turns[0].observations,
                active_plugins=("product-factory",),
            )
        )
        spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]  # type: ignore[index]
        by_name = {s["name"]: {a["key"]: a["value"] for a in s["attributes"]} for s in spans}

        plan_attrs = by_name["product-factory.build.plan_slice"]
        self.assertEqual(plan_attrs["factory.job"], {"stringValue": "build.plan_slice"})
        self.assertEqual(plan_attrs["build.feature_id"], {"stringValue": "F-04.01"})
        self.assertEqual(plan_attrs["build.complexity_tier"], {"stringValue": "Medium"})
        self.assertEqual(plan_attrs["build.decision_docs_count"], {"intValue": "1"})
        self.assertEqual(plan_attrs["build.pending_learnings_count"], {"intValue": "2"})
        self.assertEqual(plan_attrs["build.learnings_nudge_shown"], {"boolValue": True})

        impl_attrs = by_name["product-factory.build.implement"]
        self.assertEqual(impl_attrs["build.gate"], {"stringValue": "firewall"})
        self.assertEqual(impl_attrs["build.tdd_phase"], {"stringValue": "4.1"})
        self.assertEqual(impl_attrs["build.passed"], {"boolValue": False})
        self.assertEqual(impl_attrs["build.error_count"], {"intValue": "1"})
        self.assertEqual(impl_attrs["cli.outcome"], {"stringValue": "harmful_minus"})

        ref_attrs = by_name["product-factory.build.refactor"]
        self.assertEqual(ref_attrs["refactor.passed"], {"boolValue": True})
        self.assertEqual(ref_attrs["refactor.checked_files"], {"intValue": "12"})

        audit_attrs = by_name["product-factory.standards.audit"]
        self.assertEqual(audit_attrs["standards.passed"], {"boolValue": False})
        self.assertEqual(audit_attrs["standards.violation_count"], {"intValue": "2"})
        self.assertEqual(
            audit_attrs["standards.languages"],
            {"arrayValue": {"values": [{"stringValue": "python"}, {"stringValue": "typescript"}]}},
        )

        comm_attrs = by_name["product-factory.standards.sync_comments"]
        self.assertEqual(comm_attrs["standards.executable_ast_unchanged"], {"boolValue": True})
        self.assertEqual(comm_attrs["standards.comment_language"], {"stringValue": "python"})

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
