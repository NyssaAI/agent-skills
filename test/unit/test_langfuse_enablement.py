"""Responsibility: Unit tests for Group 08 Langfuse Auth Broker, upstream langfuse/skills delegation, debug v4 spans, and turn watermarks."""

from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

REPOSITORY = Path(__file__).resolve().parents[2]
SRC_DIR = REPOSITORY / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from host_doctor.doctor import diagnose_hosts  # noqa: E402
from telemetry.capture_rules import configure_capture_rules  # noqa: E402
from telemetry.host_mcp import (  # noqa: E402
    apply_host_langfuse_mcp,
    inspect_host_langfuse_mcp,
    preview_host_langfuse_mcp,
    rollback_host_langfuse_mcp,
)
from telemetry.langfuse_companion import (  # noqa: E402
    inspect_langfuse_skill_channels,
    install_or_sync_langfuse_skills,
    prune_duplicate_langfuse_projections,
)
from telemetry.langfuse_mcp_bridge import (  # noqa: E402
    build_langfuse_mcp_endpoint,
    normalize_mcp_toolsets,
    serve_langfuse_mcp_stdio,
)
from telemetry.otel_config import register_otel_namespace  # noqa: E402
from telemetry.span_payload import SessionTurnSummary, build_otlp_trace_payload  # noqa: E402
from telemetry.telemetry_tui import build_telemetry_viewmodel, configure_telemetry_sink  # noqa: E402
from telemetry.transcript_backfill import export_historical_transcripts, validate_store_connectivity  # noqa: E402
from telemetry.transcript_parser import parse_transcript_turns  # noqa: E402


class LangfuseEnablementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        (REPOSITORY / ".temp/tests").mkdir(parents=True, exist_ok=True)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(dir=REPOSITORY / ".temp/tests")
        self.sandbox = Path(self._tmp.name)
        self.fake_home = self.sandbox / "home"
        self.runtime_dir = self.fake_home / ".nyssa-ai" / "agent-skills" / "runtime"
        self.fake_home.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_mcp_bridge_forwards_sse_rotates_sealed_keys_live_and_redacts_errors(self) -> None:
        self.assertEqual(normalize_mcp_toolsets(" prompts, observations , INVALID!!, prompts "), "prompts,observations")
        self.assertEqual(
            build_langfuse_mcp_endpoint("https://us.cloud.langfuse.com/", "observations,evaluators"),
            "https://us.cloud.langfuse.com/api/public/mcp?toolsets=observations,evaluators",
        )

        configure_telemetry_sink(
            user_home=self.fake_home,
            sink="langfuse",
            url="https://us.cloud.langfuse.com",
            public_key="pk-lf-initial11",
            secret_key="sk-lf-secret-one-111111",
            mcp_toolsets="observations,prompts",
            wire_mcp_hosts=(),
        )

        seen_auth: list[tuple[str, str]] = []

        def fake_http(url: str, headers: dict[str, str], body: bytes) -> tuple[int, str, dict[str, str]]:
            req = json.loads(body.decode("utf-8"))
            seen_auth.append((url, headers.get("Authorization", "")))
            if req.get("id") == 1:
                # Rotate sealed key BEFORE request 2 arrives!
                register_otel_namespace(
                    self.fake_home,
                    secrets={"langfuse_public_key": "pk-lf-initial11", "langfuse_secret_key": "sk-lf-secret-two-222222"},
                )
                sse = 'event: message\ndata: {"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-03-26"}}\n\n'
                return 200, sse, {"Content-Type": "text/event-stream", "Mcp-Session-Id": "sid-99"}
            if req.get("method") == "notifications/initialized":
                return 202, "", {}
            return 401, "Unauthorized for Bearer sk-lf-secret-two-222222", {"Content-Type": "text/plain"}

        in_buf = io.StringIO(
            "\n".join(
                [
                    json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"}),
                    json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
                    json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
                ]
            )
            + "\n"
        )
        out_buf = io.StringIO()
        rc = serve_langfuse_mcp_stdio(user_home=self.fake_home, in_stream=in_buf, out_stream=out_buf, http_call=fake_http)
        self.assertEqual(rc, 0)

        self.assertEqual(seen_auth[0][0], "https://us.cloud.langfuse.com/api/public/mcp?toolsets=observations,prompts")
        self.assertEqual(seen_auth[0][1], "Bearer sk-lf-secret-one-111111")
        self.assertEqual(seen_auth[2][1], "Bearer sk-lf-secret-two-222222")

        out_lines = [json.loads(line) for line in out_buf.getvalue().splitlines() if line.strip()]
        self.assertEqual(len(out_lines), 2)
        self.assertEqual(out_lines[0]["id"], 1)
        self.assertIn("error", out_lines[1])
        self.assertNotIn("sk-lf-secret-two-222222", json.dumps(out_lines[1]))

    def test_host_mcp_wiring_preserves_user_entries_toggles_cleanly_and_rolls_back(self) -> None:
        agy_cfg = self.fake_home / ".gemini" / "config" / "mcp_config.json"
        agy_cfg.parent.mkdir(parents=True)
        orig_agy = json.dumps({"mcpServers": {"composio": {"url": "https://connect.composio.dev/mcp"}}}, indent=2) + "\n"
        agy_cfg.write_text(orig_agy, encoding="utf-8")

        codex_cfg = self.fake_home / ".codex" / "config.toml"
        codex_cfg.parent.mkdir(parents=True)
        orig_codex = 'model = "o3"\n'
        codex_cfg.write_text(orig_codex, encoding="utf-8")

        bridge = REPOSITORY / "skills" / "agent-telemetry" / "scripts" / "otel_traces.py"
        diff = preview_host_langfuse_mcp(
            user_home=self.fake_home,
            hosts=("antigravity", "claude-code", "codex", "cursor"),
            bridge_script=bridge,
            toolsets="observations,prompts",
        )
        self.assertIn("antigravity", diff["diffs"])
        self.assertEqual(agy_cfg.read_text(encoding="utf-8"), orig_agy)

        applied = apply_host_langfuse_mcp(
            user_home=self.fake_home,
            hosts=("antigravity", "claude-code", "codex", "cursor"),
            bridge_script=bridge,
            enable_mcp=True,
            enable_docs_mcp=True,
            toolsets="observations,prompts",
        )
        self.assertTrue(applied["passed"])
        op_id = str(applied["op_id"])

        for p in (agy_cfg, self.fake_home / ".claude.json", codex_cfg, self.fake_home / ".cursor" / "mcp.json"):
            txt = p.read_text(encoding="utf-8")
            self.assertNotIn("sk-lf-", txt)
            self.assertIn("mcp-bridge", txt)
            self.assertIn("https://langfuse.com/api/mcp", txt)
        self.assertIn("composio", agy_cfg.read_text(encoding="utf-8"))

        # Toggle off docs_mcp while keeping langfuse MCP
        apply_host_langfuse_mcp(
            user_home=self.fake_home,
            hosts=("antigravity", "codex"),
            bridge_script=bridge,
            enable_mcp=True,
            enable_docs_mcp=False,
        )
        inspected = inspect_host_langfuse_mcp(user_home=self.fake_home)
        by_host = {str(r["host"]): r for r in inspected["hosts"]}  # type: ignore[index]
        self.assertTrue(by_host["antigravity"]["langfuse_mcp"])
        self.assertFalse(by_host["antigravity"]["docs_mcp"])

        # Rollback initial op restores exact pre-existing user files
        rolled = rollback_host_langfuse_mcp(user_home=self.fake_home, op_id=op_id)
        self.assertTrue(rolled["passed"])
        self.assertEqual(agy_cfg.read_text(encoding="utf-8"), orig_agy)
        self.assertEqual(codex_cfg.read_text(encoding="utf-8"), orig_codex)

        # Dual OTLP write + MCP read validate check
        configure_telemetry_sink(
            user_home=self.fake_home,
            sink="langfuse",
            url="https://us.cloud.langfuse.com",
            public_key="pk-lf-valid11",
            secret_key="sk-lf-valid-secret-999",
        )
        ping = validate_store_connectivity(user_home=self.fake_home, transport=lambda _u, _h, _b: 200)
        self.assertTrue(ping["passed"])
        sinks_pinged = [str(s["sink"]) for s in ping["stores"]]  # type: ignore[index]
        self.assertIn("langfuse", sinks_pinged)
        self.assertIn("langfuse-mcp", sinks_pinged)

    def test_upstream_npx_skill_delegation_fallback_and_duplicate_apm_pruning(self) -> None:
        # Create both global ~/.agents/skills/langfuse and a redundant APM projection in Antigravity
        global_lf = self.fake_home / ".agents" / "skills" / "langfuse" / "SKILL.md"
        global_mig = self.fake_home / ".agents" / "skills" / "migrate-to-langfuse" / "SKILL.md"
        global_lf.parent.mkdir(parents=True)
        global_mig.parent.mkdir(parents=True)
        global_lf.write_text("---\nname: langfuse\n---\n# Langfuse\n", encoding="utf-8")
        global_mig.write_text("---\nname: migrate-to-langfuse\n---\n# Migrate\n", encoding="utf-8")

        dup_apm = self.fake_home / ".gemini" / "config" / "plugins" / "langfuse" / "skills" / "langfuse" / "SKILL.md"
        dup_apm.parent.mkdir(parents=True)
        dup_apm.write_text("---\nname: langfuse\n---\n# Duplicate\n", encoding="utf-8")

        channels = inspect_langfuse_skill_channels(user_home=self.fake_home)
        self.assertTrue(channels["installed"])
        self.assertTrue(channels["migrate_skill_installed"])
        self.assertTrue(channels["has_duplicates"])
        self.assertIn("antigravity", channels["duplicate_apm_hosts"])  # type: ignore[arg-type]

        # Host doctor surfaces COMPANION-DUPLICATE-SKILL warning without failing overall passed=True
        doc_rep = diagnose_hosts(repo_root=REPOSITORY, user_home=self.fake_home)
        self.assertTrue(doc_rep.passed)
        self.assertTrue(any(f.rule_id == "COMPANION-DUPLICATE-SKILL" for f in doc_rep.root_findings))

        # Delegated install invokes npx skills add with both langfuse and migrate-to-langfuse and prunes duplicate APM dir
        captured_cmd: list[str] = []

        def fake_npx(cmd: list[str]) -> tuple[int, str, str]:
            captured_cmd.extend(cmd)
            return 0, '{"version": "1.15.0"}', ""

        res = install_or_sync_langfuse_skills(
            user_home=self.fake_home,
            npx_bin="npx",
            npx_runner=fake_npx,
        )
        self.assertTrue(res["passed"])
        self.assertEqual(res["channel"], "npx-agents-skills")
        self.assertIn("langfuse", captured_cmd)
        self.assertIn("migrate-to-langfuse", captured_cmd)
        self.assertFalse(dup_apm.exists())
        self.assertTrue(global_lf.is_file())

        # APM fallback when npx is absent preserves BOTH langfuse and migrate-to-langfuse
        fallback_home = self.sandbox / "fallback_home"
        fallback_home.mkdir()
        local_pkg = self.sandbox / "langfuse-pkg"
        (local_pkg / "skills" / "langfuse").mkdir(parents=True)
        (local_pkg / "skills" / "migrate-to-langfuse").mkdir(parents=True)
        (local_pkg / ".claude-plugin").mkdir(parents=True)
        (local_pkg / ".claude-plugin" / "plugin.json").write_text('{"name":"langfuse","version":"1.15.0"}', encoding="utf-8")
        (local_pkg / "skills" / "langfuse" / "SKILL.md").write_text("---\nname: langfuse\n---\n", encoding="utf-8")
        (local_pkg / "skills" / "migrate-to-langfuse" / "SKILL.md").write_text("---\nname: migrate-to-langfuse\n---\n", encoding="utf-8")

        fb_res = install_or_sync_langfuse_skills(
            user_home=fallback_home,
            hosts=("antigravity",),
            langfuse_skill_source=str(local_pkg),
            prefer_npx=False,
        )
        self.assertTrue(fb_res["passed"])
        self.assertTrue((fallback_home / ".gemini" / "config" / "plugins" / "langfuse" / "skills" / "migrate-to-langfuse" / "SKILL.md").is_file())
        noop_dedupe = prune_duplicate_langfuse_projections(user_home=fallback_home)
        self.assertEqual(noop_dedupe["pruned_hosts"], [])

    def test_debug_v4_otlp_spans_preserve_timestamps_types_redacted_io_and_turn_watermarks(self) -> None:
        configure_telemetry_sink(
            user_home=self.fake_home,
            sink="langfuse",
            url="https://us.cloud.langfuse.com",
            public_key="pk-lf-dbg11",
            secret_key="sk-lf-dbg-secret-777777",
            wire_mcp_hosts=(),
        )
        agy_log = (
            self.fake_home
            / ".gemini"
            / "antigravity-cli"
            / "brain"
            / "conv-dbg-1"
            / ".system_generated"
            / "logs"
            / "transcript.jsonl"
        )
        agy_log.parent.mkdir(parents=True)
        turn1_lines = [
            json.dumps(
                {
                    "timestamp": "2026-12-20T10:00:00Z",
                    "role": "user",
                    "content": "<USER_REQUEST>Debug factory-build failure with key sk-lf-dbg-secret-777777</USER_REQUEST>",
                }
            ),
            json.dumps(
                {
                    "timestamp": "2026-12-20T10:00:02Z",
                    "tool_name": "invoke_subagent",
                    "arguments": {"Role": "Root Cause Investigator", "TypeName": "research", "Prompt": "Inspect failing build"},
                }
            ),
            json.dumps(
                {
                    "timestamp": "2026-12-20T10:00:05Z",
                    "tool_name": "run_command",
                    "arguments": {"CommandLine": "python plugins/product-factory/skills/factory-build/scripts/build_cli.py review"},
                    "output": "Command exited with code 1\nAssertionError: missing fixture",
                }
            ),
            json.dumps(
                {
                    "timestamp": "2026-12-20T10:00:08Z",
                    "role": "assistant",
                    "model": "gemini-2.5-pro",
                    "usage": {"input_tokens": 1200, "output_tokens": 340},
                    "content": "Found missing fixture in test suite.",
                }
            ),
        ]
        turn2_line = json.dumps(
            {
                "timestamp": "2026-12-20T10:01:00Z",
                "role": "user",
                "content": "<USER_REQUEST>Re-run verification</USER_REQUEST>",
            }
        )
        agy_log.write_text("\n".join([*turn1_lines, turn2_line]) + "\n", encoding="utf-8")

        turns = parse_transcript_turns(agy_log, host_slug="antigravity")
        self.assertEqual(len(turns), 2)
        t1 = turns[0]
        self.assertEqual(t1.start_ns, 1797760800_000_000_000)
        self.assertEqual(t1.end_ns, 1797760808_000_000_000)
        self.assertEqual(t1.model_name, "gemini-2.5-pro")
        self.assertEqual(t1.input_tokens, 1200)
        self.assertEqual(t1.output_tokens, 340)
        self.assertFalse(t1.has_error)
        self.assertTrue(any(o.name == "run_command" and o.status == "error" for o in t1.observations))
        self.assertNotIn("sk-lf-dbg-secret-777777", t1.user_input)

        sent_batches: list[dict[str, object]] = []

        def capture_transport(_url: str, _hdrs: dict[str, str], body: bytes) -> int:
            sent_batches.append(json.loads(body.decode("utf-8")))
            return 200

        # Sample-first export (--sample 1) exports only turn-1 and returns Langfuse deep link + quota notice
        sample_res = export_historical_transcripts(
            user_home=self.fake_home,
            runtime_root=self.runtime_dir,
            sample_limit=1,
            transport=capture_transport,
        )
        self.assertEqual(sample_res["exported_turns"], 1)
        self.assertEqual(sample_res["langfuse_traces_url"], "https://us.cloud.langfuse.com/traces")
        self.assertIn("volume", str(sample_res["quota_notice"]))
        self.assertEqual(len(sent_batches), 1)
        first_json = json.dumps(sent_batches[0])
        self.assertIn("1797760800000000000", first_json)
        self.assertIn("langfuse.trace.input", first_json)
        self.assertIn("langfuse.observation.type", first_json)
        self.assertIn('"stringValue": "generation"', first_json)
        self.assertIn('"stringValue": "agent"', first_json)
        self.assertIn('"stringValue": "tool"', first_json)
        self.assertIn("Root Cause Investigator", first_json)
        self.assertIn("gemini-2.5-pro", first_json)
        self.assertNotIn("sk-lf-dbg-secret-777777", first_json)

        # Full run exports only remaining turn-2 (turn-1 is skipped by per-turn watermark!)
        sent_batches.clear()
        rem_res = export_historical_transcripts(
            user_home=self.fake_home,
            runtime_root=self.runtime_dir,
            transport=capture_transport,
        )
        self.assertEqual(rem_res["exported_turns"], 1)
        self.assertEqual(len(sent_batches), 1)

        # Appending turn-3 to the growing transcript exports ONLY turn-3 (0 duplicate re-sends of turn-1 or turn-2!)
        turn3_line = json.dumps(
            {"timestamp": "2026-12-20T10:02:00Z", "role": "user", "content": "<USER_REQUEST>Ship release</USER_REQUEST>"}
        )
        with agy_log.open("a", encoding="utf-8") as fh:
            fh.write(turn3_line + "\n")

        sent_batches.clear()
        grow_res = export_historical_transcripts(
            user_home=self.fake_home,
            runtime_root=self.runtime_dir,
            transport=capture_transport,
        )
        self.assertEqual(grow_res["exported_turns"], 1)
        self.assertEqual(len(sent_batches), 1)
        self.assertIn("Ship release", json.dumps(sent_batches[0]))

        # metadata-only step-down omits prompt/output bodies while keeping tags and observation types
        configure_capture_rules(user_home=self.fake_home, when="all-turns", capture_detail="metadata-only")
        meta_payload = build_otlp_trace_payload(
            SessionTurnSummary(
                session_id="s-meta",
                turn_id="t-1",
                host_name="codex",
                foundation_loaded=True,
                active_skills=("factory-build",),
                active_workflows=(),
                input_text="Sensitive prompt body",
                output_text="Sensitive output body",
                capture_detail="metadata-only",
            )
        )
        meta_str = json.dumps(meta_payload)
        self.assertNotIn("Sensitive prompt body", meta_str)
        self.assertNotIn("langfuse.trace.input", meta_str)
        self.assertIn("langfuse.observation.type", meta_str)
        vm = build_telemetry_viewmodel(user_home=self.fake_home, runtime_root=self.runtime_dir)
        self.assertEqual(vm["capture_rules"]["capture_detail"], "metadata-only")  # type: ignore[index]

    def test_antigravity_roi_spans_and_per_plugin_hook_toggles(self) -> None:
        from package_manager.hook_projector import apply_hook_projections, rollback_hook_projections
        from package_manager.hook_toggles import build_hooks_viewmodel, set_hook_toggle

        agy_multi = self.sandbox / "agy-multi.jsonl"
        agy_multi.write_text(
            "\n".join(
                [
                    json.dumps({"timestamp": "2026-12-20T12:00:00Z", "type": "USER_INPUT", "text": "<USER_REQUEST>Audit R4 ARCH-FILE</USER_REQUEST>"}),
                    json.dumps(
                        {
                            "timestamp": "2026-12-20T12:00:02Z",
                            "type": "PLANNER_RESPONSE",
                            "model": "gemini-2.5-pro",
                            "usage": {"input_tokens": 500, "output_tokens": 120, "cache_read_input_tokens": 300},
                            "tool_calls": [
                                {"name": "call_mcp_tool", "arguments": {"ToolName": "codegraph_explore", "Arguments": {"query": "hooks"}}}
                            ],
                        }
                    ),
                    json.dumps({"timestamp": "2026-12-20T12:00:03Z", "type": "GENERIC", "exit_code": 0, "text": "Found 4 symbols"}),
                    json.dumps({"timestamp": "2026-12-20T12:00:05Z", "type": "PLANNER_RESPONSE", "text": "Checked R4 and ARCH-FILE rules."}),
                    json.dumps({"timestamp": "2026-12-20T12:01:00Z", "type": "USER_INPUT", "text": "<USER_REQUEST>Run broken cmd</USER_REQUEST>"}),
                    json.dumps(
                        {
                            "timestamp": "2026-12-20T12:01:01Z",
                            "type": "PLANNER_RESPONSE",
                            "tool_calls": [{"name": "run_command", "arguments": {"CommandLine": "python skills/factory-standards/scripts/standards_cli.py audit"}}],
                        }
                    ),
                    json.dumps({"timestamp": "2026-12-20T12:01:02Z", "type": "GENERIC", "exit_code": 1, "text": "Command exited with code 1"}),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        parsed_turns = parse_transcript_turns(agy_multi, host_slug="antigravity")
        self.assertEqual(len(parsed_turns), 2)
        self.assertEqual(parsed_turns[0].cache_read_tokens, 300)
        self.assertIn("ARCH-FILE", parsed_turns[0].cited_rule_ids)
        self.assertTrue(any(o.obs_type == "retriever" and o.nav_category == "ast_graph" for o in parsed_turns[0].observations))
        self.assertTrue(parsed_turns[1].has_error)

        # Per-plugin hook discovery, toggle, projection, and rollback
        claude_cfg = self.fake_home / ".claude" / "settings.json"
        claude_cfg.parent.mkdir(parents=True, exist_ok=True)
        orig_claude = json.dumps({"hooks": {"Stop": [{"command": "echo keep-user"}]}}, indent=2) + "\n"
        claude_cfg.write_text(orig_claude, encoding="utf-8")

        hooks_vm = build_hooks_viewmodel(user_home=self.fake_home, repo_root=REPOSITORY)
        self.assertGreaterEqual(int(str(hooks_vm["total_hooks"])), 1)
        tog_res = set_hook_toggle(user_home=self.fake_home, plugin="agent-skills", enabled=True)
        self.assertTrue(tog_res["passed"])
        proj_res = apply_hook_projections(user_home=self.fake_home, repo_root=REPOSITORY, hosts=("claude-code",))
        self.assertTrue(proj_res["passed"])
        self.assertIn("keep-user", claude_cfg.read_text(encoding="utf-8"))
        rb_res = rollback_hook_projections(user_home=self.fake_home, op_id=str(proj_res["op_id"]))
        self.assertTrue(rb_res["passed"])
        self.assertEqual(claude_cfg.read_text(encoding="utf-8"), orig_claude)

    def test_fast_telemetry_status_skips_backfill_and_apm_first_companion_install(self) -> None:
        from telemetry.telemetry_tui import render_telemetry_status_markdown

        vm = build_telemetry_viewmodel(user_home=self.fake_home, runtime_root=self.runtime_dir, include_backfill=False)
        self.assertTrue(vm["backfill"]["skipped"])  # type: ignore[index]
        md = render_telemetry_status_markdown(vm)
        self.assertIn("| Sink | State | Endpoint / Auth |", md)

        captured_apm: list[str] = []

        def fake_apm(cmd: list[str]) -> tuple[int, str, str]:
            captured_apm.extend(cmd)
            return 0, "installed", ""

        res = install_or_sync_langfuse_skills(user_home=self.fake_home, apm_bin="apm", apm_runner=fake_apm)
        self.assertTrue(res["passed"])
        self.assertEqual(res["channel"], "microsoft-apm")
        self.assertIn("--skill", captured_apm)
        self.assertIn("langfuse/skills", captured_apm)


if __name__ == "__main__":
    unittest.main()
