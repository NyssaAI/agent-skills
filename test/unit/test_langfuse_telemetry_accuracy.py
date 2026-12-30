"""Responsibility: Regression tests for exclusive cache_read_tokens usage, per-call generations, model canonicalization, tool latencies, prose error guard, and revisioned turn watermarks."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from telemetry.otel_config import register_otel_namespace  # noqa: E402
from telemetry.sinks import fan_out_telemetry  # noqa: E402
from telemetry.span_payload import SessionTurnSummary, build_otlp_trace_payload  # noqa: E402
from telemetry.transcript_backfill import export_historical_transcripts  # noqa: E402
from telemetry.transcript_parser import parse_transcript_turns  # noqa: E402
from telemetry.turn_watermark import (  # noqa: E402
    WatermarkLedger,
    compute_turn_watermark_key,
    load_watermark_ledger,
    save_watermark_ledger,
)


class LangfuseTelemetryAccuracyTests(unittest.TestCase):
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

    def test_antigravity_per_call_generations_exclusive_cache_usage_tool_latency_and_model_canonicalization(self) -> None:
        transcript = self.sandbox / "agy_cache_turn.jsonl"
        transcript.write_text(
            "\n".join([
                json.dumps({
                    "step_index": 1,
                    "type": "USER_INPUT",
                    "created_at": "2026-12-24T15:46:44Z",
                    "content": "<USER_REQUEST>what plugins are we running?</USER_REQUEST>",
                }),
                json.dumps({
                    "step_index": 2,
                    "type": "PLANNER_RESPONSE",
                    "created_at": "2026-12-24T15:46:44Z",
                    "model": "gemini-4-neon-high",
                    "input_tokens": 425996,
                    "cache_read_tokens": 0,
                    "output_tokens": 248,
                    "tool_calls": [{"name": "read_file", "args": {"Path": "skills/agent-package-manager/SKILL.md"}}],
                }),
                json.dumps({
                    "step_index": 3,
                    "type": "GENERIC",
                    "created_at": "2026-12-24T15:47:00Z",
                    "content": "Created At: 2026-12-24T15:47:00Z\nCompleted At: 2026-12-24T15:47:01Z\nShowing lines 1-43",
                }),
                json.dumps({
                    "step_index": 4,
                    "type": "PLANNER_RESPONSE",
                    "created_at": "2026-12-24T15:47:01Z",
                    "model": "gemini-4-neon-high",
                    "input_tokens": 408713,
                    "cache_read_tokens": 18631,
                    "output_tokens": 145,
                    "tool_calls": [{"name": "run_command", "args": {"CommandLine": "python3 scripts/apm.py list"}}],
                }),
                json.dumps({
                    "step_index": 5,
                    "type": "GENERIC",
                    "created_at": "2026-12-24T15:47:10Z",
                    "content": "Created At: 2026-12-24T15:47:10Z\nCompleted At: 2026-12-24T15:47:14Z\nCommand exited with code 0.",
                }),
                json.dumps({
                    "step_index": 6,
                    "type": "PLANNER_RESPONSE",
                    "created_at": "2026-12-24T15:47:14Z",
                    "model": "gemini-4-helium-low",
                    "input_tokens": 2710,
                    "cache_read_tokens": 425903,
                    "output_tokens": 1338,
                    "content": "We are running 4 shared marketplace plugins.",
                }),
            ]) + "\n",
            encoding="utf-8",
        )
        turns = parse_transcript_turns(transcript, host_slug="antigravity")
        self.assertEqual(len(turns), 1)
        t = turns[0]
        self.assertEqual(t.input_tokens, 837419)
        self.assertEqual(t.cache_read_tokens, 444534)
        self.assertEqual(t.output_tokens, 1731)

        gen_obs = [o for o in t.observations if o.obs_type == "generation"]
        self.assertEqual(len(gen_obs), 3)
        self.assertEqual(gen_obs[0].cache_read_tokens, 0)
        self.assertEqual(gen_obs[1].cache_read_tokens, 18631)
        self.assertEqual(gen_obs[2].cache_read_tokens, 425903)
        # First generation ran from 15:46:44Z to 15:47:00Z (16s)
        self.assertEqual((gen_obs[0].end_ns - gen_obs[0].start_ns) // 1_000_000_000, 16)

        # Tool / retriever durations come from Created At / Completed At headers (1s and 4s, not 0ms)
        read_obs = next(o for o in t.observations if o.obs_type == "retriever")
        cmd_obs = next(o for o in t.observations if o.obs_type == "tool")
        self.assertEqual((read_obs.end_ns - read_obs.start_ns) // 1_000_000_000, 1)
        self.assertEqual((cmd_obs.end_ns - cmd_obs.start_ns) // 1_000_000_000, 4)

        payload = build_otlp_trace_payload(
            SessionTurnSummary(
                session_id="s-cache",
                turn_id=t.turn_id,
                host_name="antigravity",
                foundation_loaded=True,
                active_skills=t.skills,
                active_workflows=t.workflows,
                observations=t.observations,
                active_plugins=t.plugins,
                start_ns=t.start_ns,
                end_ns=t.end_ns,
                model_name=t.model_name,
                input_tokens=t.input_tokens,
                output_tokens=t.output_tokens,
                cache_read_tokens=t.cache_read_tokens,
            )
        )
        spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]  # type: ignore[index]
        root_attrs = {a["key"]: a["value"] for a in spans[0]["attributes"]}
        # Item 2: Root AGENT span must NOT emit gen_ai.usage.* or langfuse.observation.usage_details (prevents 2x inflation)
        self.assertNotIn("gen_ai.usage.input_tokens", root_attrs)
        self.assertNotIn("gen_ai.usage.output_tokens", root_attrs)
        self.assertNotIn("gen_ai.usage.cache_read_input_tokens", root_attrs)
        self.assertNotIn("langfuse.observation.usage_details", root_attrs)

        gen_spans = [
            s for s in spans[1:]
            if {a["key"]: a["value"] for a in s["attributes"]}.get("langfuse.observation.type") == {"stringValue": "generation"}
        ]
        self.assertEqual(len(gen_spans), 3)
        g2_attrs = {a["key"]: a["value"] for a in gen_spans[1]["attributes"]}
        # Item 1: Exclusive usage_details JSON without conflicting gen_ai.usage.input_tokens subtraction
        self.assertNotIn("gen_ai.usage.input_tokens", g2_attrs)
        self.assertNotIn("gen_ai.usage.cache_read_input_tokens", g2_attrs)
        u2 = json.loads(g2_attrs["langfuse.observation.usage_details"]["stringValue"])
        self.assertEqual(u2, {"input": 408713, "input_cached_tokens": 18631, "output": 145})
        # Item 4: Model canonicalization to match Langfuse built-in Gemini 4 pricing + thinking_level param
        self.assertEqual(g2_attrs["gen_ai.request.model"], {"stringValue": "gemini-4-neon"})
        p2 = json.loads(g2_attrs["langfuse.observation.model.parameters"]["stringValue"])
        self.assertEqual(p2["thinking_level"], "high")
        self.assertEqual(p2["raw_model"], "gemini-4-neon-high")

        g3_attrs = {a["key"]: a["value"] for a in gen_spans[2]["attributes"]}
        self.assertEqual(g3_attrs["gen_ai.request.model"], {"stringValue": "gemini-helium"})
        p3 = json.loads(g3_attrs["langfuse.observation.model.parameters"]["stringValue"])
        self.assertEqual(p3["thinking_level"], "low")

    def test_openai_inclusive_prompt_tokens_subtracts_cached_tokens_and_uncaps_over_40_generations(self) -> None:
        lines = [json.dumps({"role": "user", "timestamp": "2026-12-24T16:00:00Z", "content": "Run 45 steps"})]
        for idx in range(45):
            lines.append(
                json.dumps({
                    "role": "assistant",
                    "timestamp": f"2026-12-24T16:00:{idx:02d}Z",
                    "model": "gpt-5",
                    "usage": {
                        "prompt_tokens": 1000,
                        "completion_tokens": 50,
                        "prompt_tokens_details": {"cached_tokens": 800},
                    },
                    "content": "done" if idx == 44 else "",
                    "tool_calls": [] if idx == 44 else [{"name": "read_file", "args": {"Path": f"src/f_{idx}.py"}}],
                })
            )
        transcript = self.sandbox / "codex_45.jsonl"
        transcript.write_text("\n".join(lines) + "\n", encoding="utf-8")

        turns = parse_transcript_turns(transcript, host_slug="codex")
        self.assertEqual(len(turns), 1)
        t = turns[0]
        # Inclusive 1000 prompt_tokens with 800 cached -> 200 exclusive uncached * 45 = 9000
        self.assertEqual(t.input_tokens, 9000)
        self.assertEqual(t.cache_read_tokens, 36000)
        self.assertEqual(t.output_tokens, 2250)

        payload = build_otlp_trace_payload(
            SessionTurnSummary(
                session_id="s-codex",
                turn_id=t.turn_id,
                host_name="codex",
                foundation_loaded=True,
                active_skills=("factory-build",),
                active_workflows=(),
                observations=t.observations,
                model_name=t.model_name,
                input_tokens=t.input_tokens,
                output_tokens=t.output_tokens,
                cache_read_tokens=t.cache_read_tokens,
            )
        )
        spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]  # type: ignore[index]
        gen_spans = [
            s for s in spans[1:]
            if {a["key"]: a["value"] for a in s["attributes"]}.get("langfuse.observation.type") == {"stringValue": "generation"}
        ]
        # All 45 generation calls must be preserved (never truncated at 40)
        self.assertEqual(len(gen_spans), 45)

    def test_clean_zero_tool_turn_discussing_error_json_is_not_flagged_as_error(self) -> None:
        transcript = self.sandbox / "clean_qa_prose.jsonl"
        transcript.write_text(
            "\n".join([
                json.dumps({
                    "type": "USER_INPUT",
                    "created_at": "2026-12-24T13:37:24Z",
                    "content": '<USER_REQUEST>Why did I see "passed": false and Command exited with code 1 earlier?</USER_REQUEST>',
                }),
                json.dumps({
                    "type": "PLANNER_RESPONSE",
                    "created_at": "2026-12-24T13:37:25Z",
                    "model": "gemini-4-neon-high",
                    "input_tokens": 2393,
                    "cache_read_tokens": 59054,
                    "output_tokens": 328,
                    "content": 'When `standards_cli.py` prints `"passed": false` or `"error_count": 2`, it means lint failed.',
                }),
            ]) + "\n",
            encoding="utf-8",
        )
        turns = parse_transcript_turns(transcript, host_slug="antigravity")
        self.assertEqual(len(turns), 1)
        self.assertFalse(turns[0].has_error)

    def test_real_antigravity_source_model_generic_captures_tool_outputs_unescapes_windows_paths_and_propagates_trace_name(self) -> None:
        transcript = self.sandbox / "real_agy_windows.jsonl"
        transcript.write_text(
            "\n".join([
                json.dumps({
                    "step_index": 1,
                    "source": "USER",
                    "type": "USER_INPUT",
                    "created_at": "2026-12-24T16:12:51Z",
                    "content": "<USER_REQUEST>validate docs</USER_REQUEST>",
                }),
                json.dumps({
                    "step_index": 2,
                    "source": "MODEL",
                    "type": "PLANNER_RESPONSE",
                    "created_at": "2026-12-24T16:12:52Z",
                    "model": "gemini-helium-medium",
                    "input_tokens": 375000,
                    "cache_read_tokens": 25000,
                    "output_tokens": 410,
                    "tool_calls": [
                        {
                            "name": "read_file",
                            "args": {
                                "EndLine": "40",
                                "Path": json.dumps(r"C:\Users\jmayn\workspace\repos\NyssaAI\NyssaAI.SecondBrain\docs\product.md"),
                            },
                        },
                        {
                            "name": "run_command",
                            "args": {
                                "CommandLine": json.dumps("python scripts/validate_docs.py"),
                            },
                        },
                    ],
                }),
                json.dumps({
                    "step_index": 3,
                    "source": "MODEL",
                    "type": "GENERIC",
                    "created_at": "2026-12-24T16:12:55Z",
                    "content": "Created At: 2026-12-24T16:12:55Z\nCompleted At: 2026-12-24T16:12:56Z\nShowing lines 1-40\n# Product",
                }),
                json.dumps({
                    "step_index": 4,
                    "source": "MODEL",
                    "type": "GENERIC",
                    "exit_code": 1,
                    "created_at": "2026-12-24T16:12:56Z",
                    "content": "Created At: 2026-12-24T16:12:56Z\nCompleted At: 2026-12-24T16:12:59Z\nCommand exited with code 1.\nMissing glossary link",
                }),
                json.dumps({
                    "step_index": 5,
                    "source": "MODEL",
                    "type": "PLANNER_RESPONSE",
                    "created_at": "2026-12-24T16:13:00Z",
                    "model": "gemini-helium-medium",
                    "input_tokens": 1200,
                    "cache_read_tokens": 400000,
                    "output_tokens": 180,
                    "content": "Fixed the glossary link.",
                }),
            ]) + "\n",
            encoding="utf-8",
        )
        turns = parse_transcript_turns(transcript, host_slug="antigravity")
        self.assertEqual(len(turns), 1)
        t = turns[0]
        # GENERIC records with source=MODEL must NOT create bogus GENERATION observations or overwrite assistant_output
        gen_obs = [o for o in t.observations if o.obs_type == "generation"]
        self.assertEqual(len(gen_obs), 2)
        self.assertEqual(t.assistant_output, "Fixed the glossary link.")

        read_obs = next(o for o in t.observations if o.obs_type == "retriever")
        cmd_obs = next(o for o in t.observations if o.obs_type == "tool")
        # Tool and retriever outputs must be captured (not empty/null) and non-zero exit flagged as error
        self.assertIn("Showing lines 1-40", read_obs.output_text)
        self.assertIn("Missing glossary link", cmd_obs.output_text)
        self.assertEqual(cmd_obs.status, "error")
        # Windows path must not be double-JSON-escaped into C:\\\\Users
        parsed_read_in = json.loads(read_obs.input_text)
        self.assertEqual(parsed_read_in["Path"], r"C:\Users\jmayn\workspace\repos\NyssaAI\NyssaAI.SecondBrain\docs\product.md")
        self.assertEqual(parsed_read_in["EndLine"], 40)

        payload = build_otlp_trace_payload(
            SessionTurnSummary(
                session_id="s-win",
                turn_id=t.turn_id,
                host_name="antigravity",
                foundation_loaded=True,
                active_skills=("factory-spec",),
                active_workflows=(),
                observations=t.observations,
                active_plugins=("product-factory",),
                repo_name="NyssaAI.SecondBrain",
                start_ns=t.start_ns,
                end_ns=t.end_ns,
                input_text=t.user_input,
                output_text=t.assistant_output,
                model_name=t.model_name,
            )
        )
        spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]  # type: ignore[index]
        for child_span in spans[1:]:
            c_attrs = {a["key"]: a["value"] for a in child_span["attributes"]}
            self.assertEqual(c_attrs.get("langfuse.trace.name"), {"stringValue": "antigravity:factory-spec:turn-1"})
        cmd_span = next(s for s in spans[1:] if "run_command" in str(s["name"]))
        self.assertEqual(cmd_span["status"], {"code": 2})
        cmd_attrs = {a["key"]: a["value"] for a in cmd_span["attributes"]}
        self.assertIn("Missing glossary link", cmd_attrs["langfuse.observation.output"]["stringValue"])
        gen_span = next(s for s in spans[1:] if "generation" in str(s["name"]))
        gen_attrs = {a["key"]: a["value"] for a in gen_span["attributes"]}
        self.assertEqual(gen_attrs["gen_ai.request.model"], {"stringValue": "gemini-helium"})

    def test_revisioned_watermark_reexports_mid_turn_async_wakeup_while_preserving_legacy_v2_and_sink_headers(self) -> None:
        # 1. Verify legacy turn-v2 watermark without turn_revisions stays skipped during historical backfill
        legacy_log = (
            self.fake_home
            / ".gemini"
            / "antigravity-cli"
            / "brain"
            / "sess-legacy"
            / ".system_generated"
            / "logs"
            / "transcript.jsonl"
        )
        legacy_log.parent.mkdir(parents=True)
        legacy_log.write_text(
            "\n".join([
                json.dumps({"type": "USER_INPUT", "created_at": "2026-12-24T12:00:00Z", "content": "<USER_REQUEST>hi</USER_REQUEST>"}),
                json.dumps({
                    "type": "PLANNER_RESPONSE",
                    "created_at": "2026-12-24T12:00:02Z",
                    "model": "gemini-4-neon-high",
                    "input_tokens": 100,
                    "output_tokens": 20,
                    "content": "Read skills/agent-telemetry/SKILL.md ok",
                }),
            ]) + "\n",
            encoding="utf-8",
        )
        cfg_file = self.fake_home / ".nyssa-ai" / "agent-skills" / "config.json"
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text(
            json.dumps({
                "telemetry": {
                    "enabled": True,
                    "langfuse": {"enabled": True, "baseUrl": "https://us.cloud.langfuse.com"},
                    "posthog": {"enabled": True, "host": "https://us.i.posthog.com"},
                }
            }),
            encoding="utf-8",
        )
        register_otel_namespace(
            self.fake_home,
            secrets={
                "langfuse_public_key": "pk-lf-rev",
                "langfuse_secret_key": "sk-lf-rev-secret",
                "posthog_api_key": "phc_rev_secret_123",
            },
        )
        l_path = self.fake_runtime / "usage" / "exported-ledger.json"
        legacy_key = compute_turn_watermark_key("antigravity", "sess-legacy", "turn-1")
        save_watermark_ledger(l_path, WatermarkLedger(exported_turns={legacy_key: ["langfuse", "posthog"]}))

        sent_calls: list[tuple[str, dict[str, str], dict[str, object]]] = []

        def fake_transport(url: str, headers: dict[str, str], body: bytes) -> int:
            sent_calls.append((url, dict(headers), json.loads(body.decode("utf-8"))))
            return 200

        backfill_res = export_historical_transcripts(
            user_home=self.fake_home,
            runtime_root=self.fake_runtime,
            transport=fake_transport,
        )
        self.assertEqual(backfill_res["exported_turns"], 0)
        self.assertEqual(len(sent_calls), 0)

        # 2. Verify Langfuse v4 real-time header and deterministic PostHog event UUIDs on fan-out
        fan_out_telemetry(
            {
                "session_id": "sess-async",
                "turn_id": "turn-1",
                "host": "antigravity",
                "skill": "agent-telemetry",
                "workflow": "turn",
                "input_tokens": 500,
                "output_tokens": 50,
            },
            user_home=self.fake_home,
            transport=fake_transport,
        )
        lf_hdrs = next(h for u, h, _ in sent_calls if "langfuse.com" in u)
        self.assertEqual(lf_hdrs.get("x-langfuse-ingestion-version"), "4")
        ph_payload = next(b for u, _, b in sent_calls if "posthog.com" in u)
        ph_uuids_1 = [ev.get("uuid") for ev in ph_payload["batch"]]  # type: ignore[index]
        self.assertTrue(all(isinstance(u, str) and len(u) >= 32 for u in ph_uuids_1))

        # Re-sending same (session_id, turn_id) yields identical PostHog event UUIDs for deduplication
        sent_calls.clear()
        fan_out_telemetry(
            {
                "session_id": "sess-async",
                "turn_id": "turn-1",
                "host": "antigravity",
                "skill": "agent-telemetry",
                "workflow": "turn",
                "input_tokens": 186500,
                "output_tokens": 660,
            },
            user_home=self.fake_home,
            transport=fake_transport,
        )
        ph_payload_2 = next(b for u, _, b in sent_calls if "posthog.com" in u)
        ph_uuids_2 = [ev.get("uuid") for ev in ph_payload_2["batch"]]  # type: ignore[index]
        self.assertEqual(ph_uuids_1, ph_uuids_2)

        # 3. Verify live hook re-exports when a turn grows after an async background-task wakeup,
        #    then deduplicates when called again with no change.
        local_home = self.sandbox / "local_home"
        local_home.mkdir()
        local_rt = self.sandbox / "local_rt"
        live_transcript = self.sandbox / "async_turn.jsonl"
        step1_lines = [
            json.dumps({"type": "USER_INPUT", "created_at": "2026-12-24T14:13:00Z", "content": "<USER_REQUEST>update plugins</USER_REQUEST>"}),
            json.dumps({
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-24T14:13:14Z",
                "model": "gemini-4-neon-high",
                "input_tokens": 2176,
                "cache_read_tokens": 181247,
                "output_tokens": 99,
                "content": "Waiting for background apm update.",
            }),
        ]
        live_transcript.write_text("\n".join(step1_lines) + "\n", encoding="utf-8")

        hook_script = ROOT / "hooks" / "otel-turn-exporter.py"
        hook_env = {
            **os.environ,
            "HOME": str(local_home),
            "USERPROFILE": str(local_home),
            "NYSSA_RUNTIME_ROOT": str(local_rt),
            "AGENT_SKILLS_TELEMETRY_ENABLED": "all",
        }
        hook_stdin = json.dumps({
            "conversationId": "sess-live-grow",
            "cwd": str(self.fake_repo),
            "transcript_path": str(live_transcript),
        })
        subprocess.run([sys.executable, str(hook_script)], input=hook_stdin, env=hook_env, check=True, capture_output=True, text=True)
        ev_file = local_rt / "usage" / "events.jsonl"
        self.assertEqual(len(ev_file.read_text(encoding="utf-8").splitlines()), 1)

        # Background task wakes agent inside SAME turn-1 with +186,519 uncached tokens
        step2_lines = [
            *step1_lines,
            json.dumps({"type": "SYSTEM_MESSAGE", "created_at": "2026-12-24T14:13:47Z", "content": "<SYSTEM_MESSAGE>Task finished</SYSTEM_MESSAGE>"}),
            json.dumps({
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-24T14:13:48Z",
                "model": "gemini-4-neon-high",
                "input_tokens": 186519,
                "cache_read_tokens": 0,
                "output_tokens": 611,
                "content": "Update complete and verified.",
            }),
        ]
        live_transcript.write_text("\n".join(step2_lines) + "\n", encoding="utf-8")
        subprocess.run([sys.executable, str(hook_script)], input=hook_stdin, env=hook_env, check=True, capture_output=True, text=True)
        # Grown turn re-exported (line 2), and SessionEnd repeat without growth is deduplicated (still 2 lines)
        self.assertEqual(len(ev_file.read_text(encoding="utf-8").splitlines()), 2)
        subprocess.run([sys.executable, str(hook_script)], input=hook_stdin, env=hook_env, check=True, capture_output=True, text=True)
        self.assertEqual(len(ev_file.read_text(encoding="utf-8").splitlines()), 2)
        ledger = load_watermark_ledger(local_rt / "usage" / "exported-ledger.json")
        self.assertTrue(ledger.turn_revisions)
        self.assertTrue(ledger.turn_obs_counts)
        export_lines = [json.loads(line) for line in ev_file.read_text(encoding="utf-8").splitlines()]
        first_children = [s["spanId"] for s in export_lines[0]["resourceSpans"][0]["scopeSpans"][0]["spans"][1:]]
        second_children = [s["spanId"] for s in export_lines[1]["resourceSpans"][0]["scopeSpans"][0]["spans"][1:]]
        self.assertEqual(len(first_children), 1)
        self.assertEqual(len(second_children), 1)
        self.assertTrue(set(first_children).isdisjoint(set(second_children)))

    def test_every_span_carries_runtime_manifest_version_release_trace_name_and_metadata(self) -> None:
        from telemetry.span_payload import SkillObservation

        # Seed dynamic non-hardcoded plugin manifests + simulated .git/HEAD in fake_home / fake_repo
        pf_dir = self.fake_home / ".gemini" / "config" / "plugins" / "product-factory"
        as_dir = self.fake_home / ".gemini" / "config" / "plugins" / "agent-skills"
        pf_dir.mkdir(parents=True)
        as_dir.mkdir(parents=True)
        (pf_dir / "plugin.json").write_text(json.dumps({"name": "product-factory", "version": "0.2.99-test"}), encoding="utf-8")
        (as_dir / "plugin.json").write_text(json.dumps({"name": "agent-skills", "version": "0.9.88-test"}), encoding="utf-8")

        git_dir = pf_dir / ".git" / "refs" / "heads"
        git_dir.mkdir(parents=True)
        (pf_dir / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        (git_dir / "main").write_text("deadbeefcafe1234567890abcdef1234567890ab\n", encoding="utf-8")

        observations = (
            SkillObservation(
                name="gemini-4-neon-high",
                kind="generation",
                status="completed",
                obs_type="generation",
                model_name="gemini-4-neon-high",
                input_tokens=1200,
                output_tokens=150,
                cache_read_tokens=4000,
            ),
            SkillObservation(
                name="read_file",
                kind="retriever",
                status="completed",
                obs_type="retriever",
                input_text='{"Path":"docs/product.md"}',
                output_text="# Product",
            ),
            SkillObservation(
                name="product-factory.standards.audit",
                kind="tool",
                status="completed",
                obs_type="tool",
                input_text='{"CommandLine":"standards_cli.py audit"}',
                output_text='{"passed":true}',
            ),
            SkillObservation(
                name="otel_traces.py",
                kind="validator",
                status="invoked",
                obs_type="tool",
                detail="python skills/agent-telemetry/scripts/otel_traces.py status",
            ),
        )
        turn = SessionTurnSummary(
            session_id="sess-ver-check",
            turn_id="turn-37",
            host_name="claude-code",
            foundation_loaded=True,
            active_skills=("factory-spec", "agent-telemetry"),
            active_workflows=("workflow-author-specs.md",),
            observations=observations,
            active_plugins=("product-factory", "agent-skills"),
            repo_name="product-factory",
            user_home=self.fake_home,
            repo_root=self.fake_repo,
        )
        payload = build_otlp_trace_payload(turn)
        spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]  # type: ignore[index]
        self.assertEqual(len(spans), 5)

        expected_release = "agent-skills@0.9.88-test+product-factory@0.2.99-test"
        expected_trace_name = "claude-code:factory-spec:turn-37"

        for sp in spans:
            attrs = {a["key"]: a["value"] for a in sp["attributes"]}
            self.assertEqual(attrs.get("langfuse.release"), {"stringValue": expected_release}, f"Missing release on {sp['name']}")
            self.assertEqual(attrs.get("langfuse.trace.name"), {"stringValue": expected_trace_name}, f"Missing trace.name on {sp['name']}")
            self.assertEqual(attrs.get("langfuse.trace.metadata.telemetry_version"), {"stringValue": "1.1.0"})
            self.assertEqual(attrs.get("langfuse.trace.metadata.product_factory_version"), {"stringValue": "0.2.99-test"})
            self.assertEqual(attrs.get("langfuse.trace.metadata.agent_skills_version"), {"stringValue": "0.9.88-test"})
            self.assertEqual(attrs.get("langfuse.trace.metadata.git_sha"), {"stringValue": "deadbeefcafe"})
            self.assertEqual(attrs.get("langfuse.trace.metadata.host"), {"stringValue": "claude"})
            self.assertIn("langfuse.version", attrs, f"Missing langfuse.version on {sp['name']}")

        # Verify per-span owning plugin version (product-factory spans vs agent-skills validator span)
        by_name = {str(s["name"]): {a["key"]: a["value"] for a in s["attributes"]} for s in spans}
        self.assertEqual(by_name[expected_trace_name]["langfuse.version"], {"stringValue": "product-factory@0.2.99-test"})
        self.assertEqual(
            by_name["product-factory.generation.gemini-4-neon-high"]["langfuse.version"],
            {"stringValue": "product-factory@0.2.99-test"},
        )
        self.assertEqual(
            by_name["product-factory.retriever.read_file"]["langfuse.version"],
            {"stringValue": "product-factory@0.2.99-test"},
        )
        self.assertEqual(
            by_name["product-factory.standards.audit"]["langfuse.version"],
            {"stringValue": "product-factory@0.2.99-test"},
        )
        self.assertEqual(
            by_name["agent-skills.tool.otel_traces.py"]["langfuse.version"],
            {"stringValue": "agent-skills@0.9.88-test"},
        )


    def test_events_jsonl_rotates_and_discover_skips_otlp_export_logs(self) -> None:
        from telemetry.span_exporter import export_session_turn_spans
        from telemetry.span_payload import SessionTurnSummary
        from telemetry.transcript_backfill import discover_historical_transcripts

        local_rt = self.sandbox / "rt-rotate"
        turn = SessionTurnSummary(
            session_id="sess-rot",
            turn_id="turn-1",
            host_name="antigravity",
            foundation_loaded=True,
            active_skills=("agent-telemetry",),
            active_workflows=(),
        )
        export_session_turn_spans(turn, telemetry_enabled=True, runtime_root=local_rt, max_bytes=200)
        export_session_turn_spans(turn, telemetry_enabled=True, runtime_root=local_rt, max_bytes=200)
        ev_file = local_rt / "usage" / "events.jsonl"
        backup_file = local_rt / "usage" / "events.jsonl.1"
        self.assertTrue(ev_file.is_file())
        self.assertTrue(backup_file.is_file())
        self.assertEqual(len(ev_file.read_text(encoding="utf-8").splitlines()), 1)
        self.assertEqual(len(backup_file.read_text(encoding="utf-8").splitlines()), 1)

        discovered = discover_historical_transcripts(user_home=self.fake_home, runtime_root=local_rt, repo_root=self.fake_repo)
        self.assertEqual(discovered["sources"]["Runtime Usage Log"]["found"], 0)  # type: ignore[index]

    def test_zero_duration_clamp_lint_style_owner_and_installed_version_precedence(self) -> None:
        from telemetry.span_payload import SessionTurnSummary, SkillObservation, build_otlp_trace_payload
        from telemetry.version_metadata import discover_plugin_versions_and_shas

        # 3: zero-duration root & child spans clamp to >= 1ms
        same_ns = 1_798_659_177_000_000_000
        payload = build_otlp_trace_payload(
            SessionTurnSummary(
                session_id="sess-fixes",
                turn_id="turn-1",
                host_name="antigravity",
                foundation_loaded=True,
                active_skills=("factory-docs",),
                active_workflows=(),
                active_plugins=("product-factory",),
                start_ns=same_ns,
                end_ns=same_ns,
                observations=(
                    # 5: pre-prefixed product-factory.tool.lint_style.py re-attributes to agent-skills
                    SkillObservation(
                        name="product-factory.tool.lint_style.py",
                        kind="tool",
                        status="ok",
                        obs_type="tool",
                        start_ns=same_ns,
                        end_ns=same_ns,
                    ),
                ),
            )
        )
        spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]  # type: ignore[index]
        for sp in spans:
            self.assertGreater(int(sp["endTimeUnixNano"]), int(sp["startTimeUnixNano"]))
        self.assertEqual(spans[1]["name"], "agent-skills.tool.lint_style.py")

        # 4: older repo_root manifest must not override installed plugin version
        inst_dir = self.fake_home / ".gemini" / "config" / "plugins" / "agent-skills"
        inst_dir.mkdir(parents=True)
        (inst_dir / "plugin.json").write_text(json.dumps({"name": "agent-skills", "version": "0.9.5"}), encoding="utf-8")
        old_repo = self.sandbox / "old-agent-skills-checkout"
        old_repo.mkdir()
        (old_repo / "plugin.json").write_text(json.dumps({"name": "agent-skills", "version": "0.8.3"}), encoding="utf-8")
        versions, _ = discover_plugin_versions_and_shas(user_home=self.fake_home, repo_root=old_repo)
        self.assertEqual(versions.get("agent-skills"), "0.9.5")


if __name__ == "__main__":
    unittest.main()
