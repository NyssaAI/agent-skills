"""Responsibility: Verify F-04.02 isolated sandbox host startup probes and Candidate SHA-256-pinned receipts."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from host_doctor.startup_probe import run_headless_host_probes, stage_host_sandbox  # noqa: E402


class StartupProbeTests(unittest.TestCase):
    def setUp(self) -> None:
        (ROOT / ".temp/tests").mkdir(parents=True, exist_ok=True)
        self._tmp = tempfile.TemporaryDirectory(dir=ROOT / ".temp/tests")
        self.sandbox = Path(self._tmp.name)
        self.dist_dir = self.sandbox / "dist"
        for bundle in ("portable", "antigravity", "hermes"):
            bdir = self.dist_dir / bundle
            bdir.mkdir(parents=True)
            (bdir / "assembly.json").write_text(
                json.dumps({"format": f"{bundle}-plugin", "version": "0.7.9"}),
                encoding="utf-8",
            )
            (bdir / "plugin.json").write_text(
                json.dumps({"name": "agent-skills", "version": "0.7.9"}),
                encoding="utf-8",
            )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_records_incomplete_attempt_when_cli_missing_and_valid_result_when_probed(self) -> None:
        sandbox_root = self.sandbox / "sandboxes"
        staged_dir, pkg_hash = stage_host_sandbox(
            host="Antigravity CLI",
            dist_dir=self.dist_dir,
            sandbox_root=sandbox_root,
        )
        self.assertTrue((staged_dir / "assembly.json").is_file())
        self.assertEqual(len(pkg_hash), 64)

        evals_out = self.sandbox / "evals-out"
        cand_sha = "a" * 64
        suite_sha = "b" * 64

        blocked_outcomes = run_headless_host_probes(
            repo_root=ROOT,
            dist_dir=self.dist_dir,
            candidate_digest=cand_sha,
            suite_digest=suite_sha,
            hosts=("Codex", "Grok Bot"),
            cli_runner=None,
            detect_installed_clis=False,
            output_evals_dir=evals_out,
        )
        self.assertEqual(len(blocked_outcomes), 2)
        for outcome in blocked_outcomes:
            self.assertIn(outcome.state, {"incomplete", "unverified"})
            attempt_data = json.loads(Path(outcome.receipt_path).read_text(encoding="utf-8"))
            self.assertEqual(attempt_data["candidate_sha256"], cand_sha)
            self.assertIn(attempt_data["state"], {"incomplete", "unverified"})

        def _fake_verified_runner(host: str, sandbox_ws: Path, case_id: str) -> dict[str, object]:
            return {
                "passed": True,
                "host": host,
                "sandbox": str(sandbox_ws),
                "case_id": case_id,
                "tool": "read_file",
                "checks_passed": True,
                "observations": {"foundation_delivered": True, "routed_cleanly": True},
            }

        verified_outcomes = run_headless_host_probes(
            repo_root=ROOT,
            dist_dir=self.dist_dir,
            candidate_digest=cand_sha,
            suite_digest=suite_sha,
            hosts=("Antigravity CLI",),
            cli_runner=_fake_verified_runner,
            output_evals_dir=evals_out,
        )
        self.assertEqual(len(verified_outcomes), 1)
        vo = verified_outcomes[0]
        self.assertEqual(vo.state, "Pass")
        res_json = json.loads(Path(vo.receipt_path).read_text(encoding="utf-8"))
        self.assertEqual(res_json["candidate_sha256"], cand_sha)
        self.assertEqual(res_json["suite_sha256"], suite_sha)
        zip_path = Path(vo.receipt_path).parent / res_json["artifacts"]
        self.assertTrue(zip_path.is_file())
        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
            self.assertIn("candidate/H01/request.md", names)
            self.assertIn("candidate/H03/response.json", names)
            self.assertIn("review/host-session.jsonl", names)
            self.assertIn("review/independent-review.json", names)


if __name__ == "__main__":
    unittest.main()
