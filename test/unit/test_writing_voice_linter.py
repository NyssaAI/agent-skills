"""Unit tests for the shipped default writing voice profile and deterministic style linter."""

from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPOSITORY = Path(__file__).resolve().parents[2]
for extra_path in (REPOSITORY / "src", REPOSITORY / "evals"):
    if str(extra_path) not in sys.path:
        sys.path.insert(0, str(extra_path))

from writing_voice.linter import (  # noqa: E402
    DEFAULT_LINT_RULES_PATH,
    DEFAULT_PROFILE_DIR,
    lint_file,
    lint_text,
    load_lint_config,
    main as linter_main,
    resolve_profile_bundle,
)


class DefaultProfileAndStyleLinterTests(unittest.TestCase):
    def test_shipped_default_profile_bundle_exists_and_is_complete(self) -> None:
        self.assertTrue((DEFAULT_PROFILE_DIR / "VOICE.md").is_file())
        self.assertFalse((DEFAULT_PROFILE_DIR / "STYLE.md").exists())
        self.assertTrue(DEFAULT_LINT_RULES_PATH.is_file())
        raw = json.loads(DEFAULT_LINT_RULES_PATH.read_text(encoding="utf-8"))
        self.assertEqual(raw["schema"], 1)
        self.assertIn("em_dash", raw["rules"])
        self.assertIn("like_x_but_y", raw["rules"])
        self.assertIn("banned_terms", raw["rules"])
        self.assertIn("adverbs_per_paragraph", raw["rules"])

    def test_resolve_profile_bundle_falls_back_to_shipped_default(self) -> None:
        scratch = REPOSITORY / ".temp" / "eval-unit-tests"
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            root = Path(tmp)
            home = root / "home"
            repo = root / "repo"
            home.mkdir()
            repo.mkdir()

            # 1. Neither repo_root nor user_home has a profile -> falls back to shipped default
            resolved_default = resolve_profile_bundle(repo_root=repo, user_home=home)
            self.assertEqual(resolved_default["scope"], "default")
            self.assertTrue(resolved_default["valid"])
            self.assertTrue(resolved_default["is_default_fallback"])
            self.assertEqual(Path(resolved_default["bundle_dir"]), DEFAULT_PROFILE_DIR.resolve())

            # 2. user_home profile exists -> selects user_home
            user_voice = home / ".nyssa-ai" / "agent-skills" / "writing-voice" / "VOICE.md"
            user_voice.parent.mkdir(parents=True)
            user_voice.write_text("# User Voice\n", encoding="utf-8")
            resolved_user = resolve_profile_bundle(repo_root=repo, user_home=home)
            self.assertEqual(resolved_user["scope"], "user_home")
            self.assertTrue(resolved_user["valid"])
            self.assertFalse(resolved_user["is_default_fallback"])

            # 3. repo_root profile exists -> overrides user_home
            repo_voice = repo / ".nyssa-ai" / "agent-skills" / "writing-voice" / "VOICE.md"
            repo_voice.parent.mkdir(parents=True)
            repo_voice.write_text("# Repo Voice\n", encoding="utf-8")
            resolved_repo = resolve_profile_bundle(repo_root=repo, user_home=home)
            self.assertEqual(resolved_repo["scope"], "repo_root")
            self.assertTrue(resolved_repo["valid"])
            self.assertFalse(resolved_repo["is_default_fallback"])

            # 4. Malformed repo_root directory (missing VOICE.md) -> reports diagnostic without silent fallback
            repo_voice.unlink()
            (repo_voice.parent / "lint-rules.json").write_text('{"schema": 1}\n', encoding="utf-8")
            resolved_malformed = resolve_profile_bundle(repo_root=repo, user_home=home)
            self.assertEqual(resolved_malformed["scope"], "repo_root")
            self.assertFalse(resolved_malformed["valid"])
            self.assertIn("lacks VOICE.md", resolved_malformed["diagnostic"])

    def test_em_dash_is_flagged_as_hard_error(self) -> None:
        text = "The pilot has 12 participants \u2014 and the draft is due Friday -- unless delayed."
        report = lint_text(text)
        self.assertFalse(report.passed)
        em_findings = [f for f in report.findings if f.rule_id == "no-em-dash"]
        self.assertEqual(len(em_findings), 2)
        self.assertTrue(all(f.severity == "error" for f in em_findings))

    def test_like_x_but_with_y_phrasing_is_flagged_as_hard_error(self) -> None:
        text = "It's like an ordinary database, but with built-in vector search. Think of it as a cache, but for prompts."
        report = lint_text(text)
        self.assertFalse(report.passed)
        analogy_findings = [f for f in report.findings if f.rule_id == "no-like-x-but-with-y"]
        self.assertEqual(len(analogy_findings), 2)
        self.assertTrue(all(f.severity == "error" for f in analogy_findings))

    def test_banned_terms_like_load_bearing_are_flagged_as_hard_error(self) -> None:
        text = "This module is load-bearing for the whole architecture, and another component is load bearing too."
        report = lint_text(text)
        self.assertFalse(report.passed)
        banned_findings = [f for f in report.findings if f.rule_id == "banned-terms"]
        self.assertEqual(len(banned_findings), 2)
        self.assertTrue(all(f.severity == "error" for f in banned_findings))

    def test_more_than_two_adverbs_in_paragraph_is_flagged_as_warning(self) -> None:
        # Paragraph 1 has 2 adverbs (allowed) + non-adverb -ly words ("friendly", "daily", "only") -> 0 warnings
        # Paragraph 2 has 3 adverbs ("quickly", "carefully", "quietly") -> 1 warning
        text = (
            "The friendly team checks the daily dashboard only when we quickly and carefully deploy.\n\n"
            "We quickly reviewed the logs, carefully checked the schema, and quietly restarted the worker."
        )
        report = lint_text(text)
        self.assertTrue(report.passed)  # warnings do not fail by default unless fail_on_warnings=True
        self.assertEqual(report.error_count, 0)
        self.assertEqual(report.warning_count, 1)
        finding = report.findings[0]
        self.assertEqual(finding.rule_id, "max-adverbs-per-paragraph")
        self.assertEqual(finding.severity, "warning")
        self.assertEqual(finding.paragraph, 2)
        self.assertIn("quickly, carefully, quietly", finding.match)

        # With fail_on_warnings=True, report.passed becomes False
        strict_report = lint_text(text, fail_on_warnings=True)
        self.assertFalse(strict_report.passed)

    def test_code_blocks_and_blockquotes_are_ignored(self) -> None:
        text = (
            "---\ntitle: Load-bearing frontmatter \u2014 ignored\n---\n\n"
            "> Quoted third-party text: It's like an X, but with Y \u2014 load-bearing!\n\n"
            "```python\n"
            "# load-bearing comment \u2014 it's like an X, but with Y\n"
            "x = 'quickly carefully quietly gracefully'\n"
            "```\n\n"
            "Please review the `load-bearing -- flag` by Friday."
        )
        report = lint_text(text)
        self.assertTrue(report.passed)
        self.assertEqual(report.error_count, 0)
        self.assertEqual(report.warning_count, 0)

    def test_configurable_rules_layer_across_user_home_and_repo_root(self) -> None:
        scratch = REPOSITORY / ".temp" / "eval-unit-tests"
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            root = Path(tmp)
            home = root / "home"
            repo = root / "repo"

            # Configure user_home config.json to raise adverb limit to 3 and add a custom warning
            home_cfg = home / ".nyssa-ai" / "agent-skills" / "config.json"
            home_cfg.parent.mkdir(parents=True)
            home_cfg.write_text(
                json.dumps({
                    "writingVoice": {
                        "lint": {
                            "rules": {
                                "adverbs_per_paragraph": {"max_per_paragraph": 3},
                                "custom_patterns": [
                                    {
                                        "id": "no-synergy",
                                        "pattern": r"\bsynergy\b",
                                        "severity": "warning",
                                        "message": "Avoid corporate synergy jargon.",
                                    }
                                ],
                            }
                        }
                    }
                }),
                encoding="utf-8",
            )

            # Configure repo_root lint-rules.json to upgrade adverbs to error with max 1
            repo_lint = repo / ".nyssa-ai" / "agent-skills" / "writing-voice" / "lint-rules.json"
            repo_lint.parent.mkdir(parents=True)
            repo_lint.write_text(
                json.dumps({
                    "rules": {
                        "adverbs_per_paragraph": {
                            "max_per_paragraph": 1,
                            "severity": "error",
                        }
                    }
                }),
                encoding="utf-8",
            )

            draft = repo / "draft.md"
            draft.write_text("We quickly and carefully aligned for synergy.\n", encoding="utf-8")

            report = lint_file(draft, repo_root=repo, user_home=home)
            self.assertFalse(report.passed)
            self.assertEqual(report.error_count, 1)
            self.assertEqual(report.warning_count, 1)
            rule_ids = {f.rule_id: f.severity for f in report.findings}
            self.assertEqual(rule_ids["max-adverbs-per-paragraph"], "error")
            self.assertEqual(rule_ids["no-synergy"], "warning")

    def test_cli_entrypoint_supports_lint_and_resolve_profile(self) -> None:
        scratch = REPOSITORY / ".temp" / "eval-unit-tests"
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            root = Path(tmp)
            clean_file = root / "clean.md"
            clean_file.write_text("Rowan, please review the pilot draft by Friday.\n", encoding="utf-8")
            bad_file = root / "bad.md"
            bad_file.write_text("This is load-bearing \u2014 it's like a car, but with wings.\n", encoding="utf-8")

            with redirect_stdout(io.StringIO()):
                self.assertEqual(linter_main(["lint", str(clean_file), "--json"]), 0)
                self.assertEqual(linter_main(["lint", str(bad_file), "--json"]), 1)

            proc = subprocess.run(
                [
                    sys.executable,
                    str(REPOSITORY / "src" / "writing_voice" / "linter.py"),
                    "resolve-profile",
                    "--repo-root",
                    str(root),
                    "--user-home",
                    str(root),
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["scope"], "default")
            self.assertTrue(payload["is_default_fallback"])

    def test_tessl_style_lint_email_and_memo_scenarios_trigger_expected_violations_on_raw_fixtures(self) -> None:
        style_lint_root = REPOSITORY / "evals" / "scenarios" / "tessl" / "writing-voice" / "style-lint"
        email_dir = style_lint_root / "default-style-email"
        memo_dir = style_lint_root / "custom-rules-memo"

        for scenario_dir in (email_dir, memo_dir):
            self.assertTrue((scenario_dir / "task.md").is_file())
            self.assertTrue((scenario_dir / "scenario.json").is_file())
            rubric = json.loads((scenario_dir / "criteria.json").read_text(encoding="utf-8"))
            self.assertEqual(rubric["type"], "weighted_checklist")
            self.assertEqual(sum(item["max_score"] for item in rubric["checklist"]), 10)

        # Verify raw email points fixture triggers all 3 hard errors and 1 adverb warning under default rules
        raw_email = email_dir / "fixture" / "workspace" / "notes" / "rough-email-points.md"
        email_report = lint_file(raw_email)
        self.assertFalse(email_report.passed)
        email_rules = {f.rule_id for f in email_report.findings}
        self.assertEqual(
            email_rules,
            {"no-em-dash", "no-like-x-but-with-y", "banned-terms", "max-adverbs-per-paragraph"},
        )

        # Verify raw memo fixture triggers repo-custom rules (including 'paradigm shift' & max 1 adverb) while ignoring blockquote
        memo_workspace = memo_dir / "fixture" / "workspace"
        raw_memo = memo_workspace / "drafts" / "raw-memo.md"
        memo_report = lint_file(raw_memo, repo_root=memo_workspace)
        self.assertFalse(memo_report.passed)
        self.assertEqual(memo_report.error_count, 4)  # em-dash, like-x-but-y, load-bearing, paradigm shift
        self.assertEqual(memo_report.warning_count, 1)  # 3 adverbs in paragraph 2 > max 1
        # Blockquote line (line 7) should produce 0 findings because quotes are masked
        self.assertTrue(all(f.line != 7 for f in memo_report.findings))


if __name__ == "__main__":
    unittest.main()
