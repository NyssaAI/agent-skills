"""Responsibility: Regression tests for product-factory CodeGraph attribution, non-error gate/Red spans, workflow link hygiene, script asset extraction, and root turn_total_tokens."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from telemetry.capture_rules import CaptureRules, should_export_turn  # noqa: E402
from telemetry.roi_attributes import classify_asset  # noqa: E402
from telemetry.span_payload import (  # noqa: E402
    SessionTurnSummary,
    SkillObservation,
    analyze_transcript_lines,
    build_otlp_trace_payload,
)
from telemetry.tool_observation_builder import build_single_tool_obs  # noqa: E402
from telemetry.transcript_parser import parse_transcript_turns  # noqa: E402


class ProductFactoryTelemetryFixesTests(unittest.TestCase):
    def setUp(self) -> None:
        (ROOT / ".temp/tests").mkdir(parents=True, exist_ok=True)
        self._tmp = tempfile.TemporaryDirectory(dir=ROOT / ".temp/tests")
        self.sandbox = Path(self._tmp.name)
        self.fake_home = self.sandbox / "home"
        self.fake_repo = self.sandbox / "repo"
        self.fake_home.mkdir()
        self.fake_repo.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_codegraph_explore_only_turn_activates_product_factory_and_exports(self) -> None:
        pf_dir = self.fake_home / ".gemini" / "config" / "plugins" / "product-factory"
        pf_dir.mkdir(parents=True)
        (pf_dir / "plugin.json").write_text(json.dumps({"name": "product-factory", "version": "0.3.0-test"}), encoding="utf-8")

        lines = [
            json.dumps({"step_index": 1, "type": "USER_INPUT", "created_at": "2026-12-28T14:00:00Z", "content": "<USER_REQUEST>Find callers of resolve_collector_connection</USER_REQUEST>"}),
            json.dumps({
                "step_index": 2,
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-28T14:00:01Z",
                "model": "gemini-4-neon-high",
                "input_tokens": 1200,
                "output_tokens": 90,
                "tool_calls": [{
                    "name": "call_mcp_tool",
                    "args": {"ServerName": "product-factory_codegraph", "ToolName": "codegraph_explore", "Arguments": {"symbol": "resolve_collector_connection"}},
                }],
            }),
            json.dumps({"step_index": 3, "type": "GENERIC", "created_at": "2026-12-28T14:00:02Z", "content": "Created At: 2026-12-28T14:00:02Z\nCompleted At: 2026-12-28T14:00:03Z\nFound 3 symbols\nBlast radius: 2 callers"}),
            json.dumps({"step_index": 4, "type": "PLANNER_RESPONSE", "created_at": "2026-12-28T14:00:04Z", "model": "gemini-4-neon-high", "input_tokens": 300, "cache_read_tokens": 1200, "output_tokens": 60, "content": "Found 2 callers."}),
        ]
        joined = "\n".join(lines)
        self.assertNotIn("/plugins/product-factory/", joined)
        self.assertNotIn("skills/factory-", joined)

        analysis = analyze_transcript_lines(lines)
        self.assertIn("product-factory", analysis.plugins)

        transcript = self.sandbox / "codegraph_only.jsonl"
        transcript.write_text(joined + "\n", encoding="utf-8")
        turns = parse_transcript_turns(transcript, host_slug="antigravity")
        self.assertEqual(len(turns), 1)
        turn = turns[0]
        self.assertIn("product-factory", turn.plugins)

        rules = CaptureRules(configured=True, when="plugin-used", watch_plugins=("product-factory", "agent-skills"))
        self.assertEqual(
            should_export_turn(rules=rules, active_plugins=turn.plugins, active_skills=turn.skills, has_error=turn.has_error),
            (True, "matched_plugin"),
        )

        payload = build_otlp_trace_payload(
            SessionTurnSummary(
                session_id="sess-cg-only",
                turn_id=turn.turn_id,
                host_name="antigravity",
                foundation_loaded=True,
                active_skills=turn.skills,
                active_workflows=turn.workflows,
                observations=turn.observations,
                active_plugins=turn.plugins,
                user_home=self.fake_home,
                repo_root=self.fake_repo,
            )
        )
        spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]  # type: ignore[index]
        cg_span = next(s for s in spans[1:] if "codegraph_explore" in str(s["name"]))
        cg_attrs = {a["key"]: a["value"] for a in cg_span["attributes"]}
        self.assertTrue(str(cg_attrs["langfuse.version"]["stringValue"]).startswith("product-factory@"))

        for script_cmd in ("python3 validate_docs.py --repo-root .", "python3 codegraph_mcp.py --index"):
            sc_analysis = analyze_transcript_lines([json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": script_cmd}}]})])
            self.assertIn("product-factory", sc_analysis.plugins)

    def test_standards_audit_violation_catch_and_tdd_red_firewall_are_useful_plus_not_error(self) -> None:
        audit_json = json.dumps({
            "passed": False,
            "target": "/repo/src",
            "languages": {"python": {"passed": False, "violations": ["ARCH-FILE: big.py has 380 lines (max 350)."]}},
        })
        obs_a = build_single_tool_obs(
            {
                "name": "run_command",
                "args": {"CommandLine": "python3 standards_cli.py audit --repo-root . --lang python"},
                "exit_code": 1,
                "output": f"Command exited with code 1.\n{audit_json}",
            },
            1_700_000_000_000_000_000,
        )
        assert obs_a is not None
        self.assertEqual(obs_a.name, "product-factory.standards.audit")
        self.assertEqual(obs_a.status, "completed")
        self.assertEqual(obs_a.cli_outcome, "useful_plus")
        self.assertIn(("standards.passed", False), obs_a.extra_attrs)
        self.assertIn(("standards.violation_count", 1), obs_a.extra_attrs)

        obs_b = build_single_tool_obs(
            {
                "name": "run_command",
                "args": {"CommandLine": "python3 standards_cli.py audit --repo-root . --lang all"},
                "exit_code": 1,
                "output": "Command exited with code 1.\nTraceback (most recent call last):\n  File \"standards_cli.py\", line 42\nFileNotFoundError: /missing",
            },
            1_700_000_001_000_000_000,
        )
        assert obs_b is not None
        self.assertEqual(obs_b.status, "error")
        self.assertEqual(obs_b.cli_outcome, "harmful_minus")

        fw_ok = json.dumps({"passed": True, "phase": "4.1", "errors": []})
        obs_c = build_single_tool_obs(
            {
                "name": "run_command",
                "args": {"CommandLine": "python build_cli.py firewall --phase 4.1 --repo-root . && pytest test/unit/test_new.py"},
                "exit_code": 1,
                "output": f"Command exited with code 1.\n{fw_ok}\nFAILED test/unit/test_new.py::test_red",
            },
            1_700_000_002_000_000_000,
        )
        assert obs_c is not None
        self.assertEqual(obs_c.name, "product-factory.build.implement")
        self.assertEqual(obs_c.status, "completed")
        self.assertEqual(obs_c.cli_outcome, "useful_plus")

        paired_tx = self.sandbox / "paired_audit.jsonl"
        paired_tx.write_text(
            "\n".join([
                json.dumps({"type": "USER_INPUT", "content": "<USER_REQUEST>audit</USER_REQUEST>"}),
                json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "run_command", "args": {"CommandLine": "python3 standards_cli.py audit --repo-root . --lang python"}}]}),
                json.dumps({"type": "GENERIC", "exit_code": 1, "content": f"Command exited with code 1.\n{audit_json}"}),
            ]) + "\n",
            encoding="utf-8",
        )
        paired_obs = next(o for o in parse_transcript_turns(paired_tx, host_slug="antigravity")[0].observations if o.obs_type == "tool")
        self.assertEqual((paired_obs.status, paired_obs.cli_outcome), ("completed", "useful_plus"))

        chained_pass_audit = json.dumps({
            "passed": True,
            "target": "/repo/src",
            "languages": {"python": {"passed": True, "violations": []}},
        })
        obs_chained_fail = build_single_tool_obs(
            {
                "name": "run_command",
                "args": {"CommandLine": "python3 standards_cli.py audit --repo-root . --lang python && pytest"},
                "exit_code": 1,
                "output": f"Command exited with code 1.\n{chained_pass_audit}\nFAILED test/test_foo.py::test_bar",
            },
            1_700_000_003_000_000_000,
        )
        assert obs_chained_fail is not None
        self.assertEqual((obs_chained_fail.status, obs_chained_fail.cli_outcome), ("error", "harmful_minus"))

        missing_sdk_audit = json.dumps({
            "passed": False,
            "target": "/repo/src",
            "languages": {"go": {"passed": False, "output": "Missing required 'go' executable on PATH or standard SDK install locations."}},
        })
        obs_missing_sdk = build_single_tool_obs(
            {
                "name": "run_command",
                "args": {"CommandLine": "python3 standards_cli.py audit --repo-root . --lang all"},
                "exit_code": 1,
                "output": f"Command exited with code 1.\n{missing_sdk_audit}",
            },
            1_700_000_004_000_000_000,
        )
        assert obs_missing_sdk is not None
        self.assertEqual((obs_missing_sdk.status, obs_missing_sdk.cli_outcome), ("error", "harmful_minus"))

    def test_reading_skill_md_does_not_inflate_active_workflows_with_triage_links(self) -> None:
        lines = [
            json.dumps({"type": "USER_INPUT", "content": "<USER_REQUEST>implement F-01</USER_REQUEST>"}),
            json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file", "args": {"Path": "/root/.gemini/config/plugins/product-factory/skills/factory-build/SKILL.md"}}]}),
            json.dumps({
                "type": "GENERIC",
                "content": (
                    "Showing lines 1-60 of 60\n| Intent | Runbook |\n| --- | --- |\n"
                    "| Plan | [workflow-plan.md](references/workflow-plan.md) |\n"
                    "| Implement | [workflow-implement.md](references/workflow-implement.md) |\n"
                    "| Debug | [workflow-debug.md](references/workflow-debug.md) |\n"
                    "| Review | [workflow-review.md](references/workflow-review.md) |\n"
                    "| Refactor | [workflow-refactor.md](references/workflow-refactor.md) |\n"
                ),
            }),
            json.dumps({"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file", "args": {"Path": "/root/.gemini/config/plugins/product-factory/skills/factory-build/references/workflow-implement.md"}}]}),
            json.dumps({"type": "GENERIC", "content": "Showing lines 1-80 of 80\n# Workflow: Implement"}),
            json.dumps({"type": "PLANNER_RESPONSE", "content": "Implemented F-01."}),
        ]
        analysis = analyze_transcript_lines(lines)
        self.assertEqual(analysis.workflows, ("workflow-implement.md",))

    def test_classify_asset_extracts_script_path_instead_of_shell_command_tail(self) -> None:
        asset_kind, asset_path = classify_asset(
            'export PATH="/usr/local/lib/dotnet:$PATH"\n'
            'python3 "/root/.gemini/config/plugins/product-factory/skills/factory-standards/scripts/standards_cli.py" '
            "audit --repo-root /srv/repos/NyssaAI/NyssaAI.Server --lang all && git status -sb"
        )
        self.assertEqual(asset_kind, "script")
        self.assertTrue(asset_path.endswith("skills/factory-standards/scripts/standards_cli.py"), f"Unexpected asset_path: {asset_path!r}")
        self.assertNotIn("&&", asset_path)
        self.assertNotIn("export PATH", asset_path)

        win_kind, win_path = classify_asset(
            r"python C:\Users\RUNNER~1\.claude\plugins\product-factory\skills\factory-standards\scripts\standards_cli.py audit --repo-root ."
        )
        self.assertEqual(win_kind, "script")
        self.assertEqual(win_path, "C:/Users/RUNNER~1/.claude/plugins/product-factory/skills/factory-standards/scripts/standards_cli.py")

        tilde_kind, tilde_path = classify_asset(
            "python3 ~/.gemini/config/plugins/product-factory/skills/factory-standards/scripts/standards_cli.py audit"
        )
        self.assertEqual(tilde_kind, "script")
        self.assertEqual(tilde_path, "~/.gemini/config/plugins/product-factory/skills/factory-standards/scripts/standards_cli.py")

    def test_root_span_includes_non_billing_turn_total_tokens_without_double_counting_usage_details(self) -> None:
        turn = SessionTurnSummary(
            session_id="sess-turn-tokens",
            turn_id="turn-1",
            host_name="antigravity",
            foundation_loaded=True,
            active_skills=("factory-build",),
            active_workflows=("workflow-implement.md",),
            active_plugins=("product-factory",),
            observations=(
                SkillObservation(name="gemini-4-neon-high", kind="generation", status="completed", obs_type="generation", model_name="gemini-4-neon-high", input_tokens=1000, output_tokens=200, cache_read_tokens=5000),
                SkillObservation(name="gemini-4-neon-high", kind="generation", status="completed", obs_type="generation", model_name="gemini-4-neon-high", input_tokens=500, output_tokens=100, cache_read_tokens=6000),
            ),
        )
        payload = build_otlp_trace_payload(turn)
        spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]  # type: ignore[index]
        root_attrs = {a["key"]: a["value"] for a in spans[0]["attributes"]}
        self.assertEqual(root_attrs.get("agent_skills.turn_total_tokens"), {"intValue": "12800"})
        self.assertNotIn("langfuse.observation.usage_details", root_attrs)

        child_gen_spans = spans[1:]
        self.assertEqual(len(child_gen_spans), 2)
        for gen_span in child_gen_spans:
            g_attrs = {a["key"]: a["value"] for a in gen_span["attributes"]}
            self.assertIn("langfuse.observation.usage_details", g_attrs)


if __name__ == "__main__":
    unittest.main()
