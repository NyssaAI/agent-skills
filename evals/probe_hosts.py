"""CLI entrypoint for F-04.02 isolated sandbox headless host startup probes."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "evals") not in sys.path:
    sys.path.insert(0, str(ROOT / "evals"))

from host_doctor.startup_probe import run_headless_host_probes  # noqa: E402
import report as eval_report  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", action="append", default=None, help="Specific host(s) to probe.")
    parser.add_argument("--dist-dir", type=Path, default=ROOT / ".temp" / "dist")
    parser.add_argument("--output-dir", type=Path, default=ROOT / ".temp" / "evals")
    args = parser.parse_args(argv)

    cand = eval_report.candidate_sha256()
    s_sha = eval_report.suite_sha256("startup-and-discovery")
    outcomes = run_headless_host_probes(
        repo_root=ROOT,
        dist_dir=args.dist_dir,
        candidate_digest=cand,
        suite_digest=s_sha,
        hosts=args.host,
        output_evals_dir=args.output_dir,
    )
    print(json.dumps({"candidate_sha256": cand, "outcomes": [asdict(o) for o in outcomes]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
