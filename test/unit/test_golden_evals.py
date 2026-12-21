"""Unit tests verifying Golden-Record behavioral evaluation fixtures across all 6 agent-skills skills."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from eval_harness.golden_grader import self_test_fixtures


class AgentSkillsGoldenEvalTests(unittest.TestCase):
    def test_all_six_skill_golden_fixtures_pass_self_test(self) -> None:
        result = self_test_fixtures(ROOT)
        self.assertTrue(result["passed"], msg=result)
        self.assertEqual(result["tested"], 7)


if __name__ == "__main__":
    unittest.main()
