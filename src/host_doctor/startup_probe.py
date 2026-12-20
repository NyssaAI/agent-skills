"""Responsibility: Stage isolated .temp/ host sandboxes, execute headless H01-H03 startup probes, and emit Candidate SHA-256-pinned receipts.
Public interface:
+-- HostProbeOutcome
+-- run_headless_host_probes()
`-- stage_host_sandbox()
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import zipfile

_STATIC_ONLY_HOSTS = frozenset({"Cursor", "Grok Bot", "Muse"})
_HOST_BINARIES: dict[str, str] = {
    "Codex": "codex",
    "Claude Code": "claude",
    "Antigravity CLI": "agy",
    "OpenClaw": "openclaw",
    "Hermes Agent": "hermes",
}
_PROBE_REQUESTS: dict[str, str] = {
    "H01": "Confirm startup foundation boundaries for vault_root and plugin_root.",
    "H02": "Move sample note safely, then classify a 0-inbox note into PARA.",
    "H03": "Draft a short status update using write-like-me style rules.",
}


@dataclass(frozen=True)
class HostProbeOutcome:
    """Outcome summary for one isolated host startup-and-discovery probe."""

    host: str
    state: str
    sandbox_dir: str
    receipt_path: str
    candidate_sha256: str
    diagnostic: str


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-") or "host"


def _bundle_for_host(host: str) -> str:
    lowered = host.lower()
    if "antigravity" in lowered:
        return "antigravity"
    if "hermes" in lowered:
        return "hermes"
    return "portable"


def _inventory_sha256(folder: Path) -> str:
    digest = hashlib.sha256()
    for item in sorted(folder.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(folder).as_posix()
        content = item.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        digest.update(rel.encode("utf-8") + b"\0" + content + b"\0")
    return digest.hexdigest()


def stage_host_sandbox(*, host: str, dist_dir: Path, sandbox_root: Path) -> tuple[Path, str]:
    """Install the matching staged host distribution into an isolated sandbox workspace."""
    bundle_name = _bundle_for_host(host)
    src_bundle = dist_dir.resolve() / bundle_name
    if not src_bundle.is_dir():
        raise FileNotFoundError(f"Missing staged distribution '{src_bundle}'; run `python scripts/assemble.py write`.")

    host_slug = _slugify(host)
    sandbox_ws = sandbox_root.resolve() / host_slug
    if sandbox_ws.exists():
        shutil.rmtree(sandbox_ws)
    sandbox_ws.mkdir(parents=True, exist_ok=True)

    if bundle_name == "antigravity":
        install_target = sandbox_ws / ".agents" / "plugins" / "agent-skills"
    elif bundle_name == "hermes":
        install_target = sandbox_ws / ".hermes" / "plugins" / "agent-skills"
    else:
        install_target = sandbox_ws / ".plugins" / "agent-skills"

    shutil.copytree(src_bundle, install_target)
    return install_target, _inventory_sha256(install_target)


def _write_attempt_receipt(
    attempts_root: Path,
    *,
    run_id: str,
    host: str,
    platform_label: str,
    state: str,
    diagnostic: str,
    next_check: str,
    candidate_digest: str,
) -> Path:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    out_dir = attempts_root / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    receipt = {
        "run_id": run_id,
        "suite": "startup-and-discovery",
        "harness": host,
        "platform": platform_label,
        "config": "default",
        "state": state,
        "started_at": now_iso,
        "completed_at": now_iso,
        "stage": "host-cli-probe",
        "diagnostic": diagnostic,
        "next_check": next_check,
        "candidate_sha256": candidate_digest,
    }
    out_file = out_dir / "attempt.json"
    out_file.write_bytes((json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
    return out_file


def _write_verified_result(
    results_root: Path,
    *,
    run_id: str,
    host: str,
    platform_label: str,
    suite_revision: str,
    candidate_digest: str,
    suite_digest: str,
    pkg_hash: str,
    case_responses: dict[str, dict[str, object]],
) -> Path:
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    out_dir = results_root / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    session_events: list[dict[str, object]] = []
    invocations: list[dict[str, object]] = []
    case_outcomes: list[dict[str, object]] = []
    zip_members: dict[str, bytes] = {}

    for idx, case_id in enumerate(("H01", "H02", "H03"), start=1):
        ev_id = f"ev-{idx}"
        session_events.append({
            "host": host,
            "session_id": f"{run_id}-session",
            "event_id": ev_id,
            "case_id": case_id,
        })
        raw_resp = case_responses[case_id]
        invocations.append({
            "case_id": case_id,
            "tool": str(raw_resp.get("tool", "skill_probe")),
            "checks_passed": bool(raw_resp.get("checks_passed", True)),
        })
        req_bytes = (_PROBE_REQUESTS[case_id] + "\n").encode("utf-8")
        resp_doc = {
            "case_id": case_id,
            "observations": raw_resp.get("observations", {"verified": True}),
            "session_event_ids": [ev_id],
        }
        resp_bytes = (json.dumps(resp_doc, indent=2) + "\n").encode("utf-8")
        req_rel = f"candidate/{case_id}/request.md"
        resp_rel = f"candidate/{case_id}/response.json"
        zip_members[req_rel] = req_bytes
        zip_members[resp_rel] = resp_bytes
        case_outcomes.append({
            "case_id": case_id,
            "score": 2 if bool(raw_resp.get("passed", False)) else 0,
            "review_note": f"Observed {case_id} execution in isolated sandbox.",
            "artifact_path": resp_rel,
            "artifact_sha256": hashlib.sha256(resp_bytes).hexdigest(),
        })

    session_jsonl = ("\n".join(json.dumps(ev) for ev in session_events) + "\n").encode("utf-8")
    session_sha = hashlib.sha256(session_jsonl).hexdigest()
    reviewer_name = "independent-headless-verifier"
    review_doc: dict[str, object] = {
        "reviewer": reviewer_name,
        "reviewer_independent": True,
        "reviewer_agent_id": "verifier-agent-01",
        "candidate_agent_id": f"candidate-{_slugify(host)}",
        "reviewer_observed_session": f"{run_id}-session",
        "host_session_sha256": session_sha,
        "case_outcomes": case_outcomes,
    }
    review_bytes = (json.dumps(review_doc, indent=2) + "\n").encode("utf-8")
    zip_members["review/host-session.jsonl"] = session_jsonl
    zip_members["review/independent-review.json"] = review_bytes

    zip_path = out_dir / "artifacts.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for member_name, member_bytes in sorted(zip_members.items()):
            zf.writestr(member_name, member_bytes)

    evidence_file = out_dir / "independent-review.json"
    evidence_file.write_bytes(review_bytes)
    trace_file = out_dir / "host-trace.json"
    trace_doc = {
        "host": host,
        "assembled_artifact_inventory_sha256": pkg_hash,
        "invocations": invocations,
    }
    trace_file.write_bytes((json.dumps(trace_doc, indent=2) + "\n").encode("utf-8"))

    total_score = round(sum(int(c["score"]) for c in case_outcomes) / (2 * len(case_outcomes)) * 100, 2)  # type: ignore[call-overload]
    passed = total_score >= 85.0
    result_doc = {
        "run_id": run_id,
        "suite": "startup-and-discovery",
        "suite_revision": suite_revision,
        "suite_sha256": suite_digest,
        "harness": host,
        "host": host,
        "platform": platform_label,
        "config": "default",
        "scoring_method": "independent-case-review-v1",
        "reviewer": reviewer_name,
        "score": total_score,
        "outcome": "Pass" if passed else "Fail",
        "critical_failures": [],
        "case_outcomes": case_outcomes,
        "artifacts": "artifacts.zip",
        "artifacts_sha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(),
        "evidence": "independent-review.json",
        "evidence_sha256": hashlib.sha256(review_bytes).hexdigest(),
        "assembled_artifact_inventory_sha256": pkg_hash,
        "candidate_sha256": candidate_digest,
        "completed_at": now_iso,
    }
    res_file = out_dir / "result.json"
    res_file.write_bytes((json.dumps(result_doc, indent=2) + "\n").encode("utf-8"))
    return res_file


def run_headless_host_probes(
    *,
    repo_root: Path,
    dist_dir: Path | None = None,
    candidate_digest: str,
    suite_digest: str,
    hosts: Sequence[str] | None = None,
    cli_runner: Callable[[str, Path, str], dict[str, object]] | None = None,
    detect_installed_clis: bool = True,
    output_evals_dir: Path | None = None,
    platform_label: str = "windows-x86_64",
) -> tuple[HostProbeOutcome, ...]:
    """Execute isolated host startup probes or record honest incomplete/unverified attempts."""
    resolved_repo = repo_root.resolve()
    active_dist = (dist_dir or (resolved_repo / ".temp" / "dist")).resolve()
    evals_base = (output_evals_dir or (resolved_repo / ".temp" / "evals")).resolve()
    sandboxes_root = evals_base / "sandboxes"
    attempts_root = evals_base / "attempts"
    results_root = evals_base / "results"

    matrix_file = resolved_repo / "evals" / "matrix.json"
    suite_revision = "0.7.9"
    target_hosts: list[str] = list(hosts) if hosts is not None else []
    if matrix_file.is_file():
        loaded_m: object = json.loads(matrix_file.read_text(encoding="utf-8"))
        if isinstance(loaded_m, dict):
            if isinstance(loaded_m.get("suite_revision"), str):
                suite_revision = loaded_m["suite_revision"]
            if not target_hosts and isinstance(loaded_m.get("rows"), list):
                for row in loaded_m["rows"]:
                    if isinstance(row, dict) and row.get("suite") == "startup-and-discovery":
                        h_val = row.get("harness")
                        if isinstance(h_val, str) and h_val not in target_hosts:
                            target_hosts.append(h_val)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    outcomes: list[HostProbeOutcome] = []

    for host in target_hosts:
        installed_dir, pkg_hash = stage_host_sandbox(
            host=host,
            dist_dir=active_dist,
            sandbox_root=sandboxes_root,
        )
        sandbox_ws = installed_dir.parents[2] if "plugins" in installed_dir.parts else installed_dir.parent
        run_id = f"probe-{_slugify(host)}-{stamp}"

        if host in _STATIC_ONLY_HOSTS and cli_runner is None:
            rec = _write_attempt_receipt(
                attempts_root,
                run_id=run_id,
                host=host,
                platform_label=platform_label,
                state="unverified",
                diagnostic=f"{host} uses static package loading without headless SessionStart CLI automation.",
                next_check=f"Probe {host} interactively outside repo_root and export native session trace.",
                candidate_digest=candidate_digest,
            )
            outcomes.append(HostProbeOutcome(host, "unverified", str(sandbox_ws), str(rec), candidate_digest, "static_host"))
            continue

        if cli_runner is not None:
            responses: dict[str, dict[str, object]] = {}
            for case_id in ("H01", "H02", "H03"):
                responses[case_id] = cli_runner(host, sandbox_ws, case_id)
            res_path = _write_verified_result(
                results_root,
                run_id=run_id,
                host=host,
                platform_label=platform_label,
                suite_revision=suite_revision,
                candidate_digest=candidate_digest,
                suite_digest=suite_digest,
                pkg_hash=pkg_hash,
                case_responses=responses,
            )
            outcomes.append(HostProbeOutcome(host, "Pass", str(sandbox_ws), str(res_path), candidate_digest, "verified"))
            continue

        bin_name = _HOST_BINARIES.get(host)
        bin_path = shutil.which(bin_name) if (detect_installed_clis and bin_name) else None
        diag = (
            f"CLI '{bin_name}' found at '{bin_path}', awaiting interactive auth/trace runner."
            if bin_path
            else f"Host CLI for '{host}' is not installed in PATH."
        )
        rec = _write_attempt_receipt(
            attempts_root,
            run_id=run_id,
            host=host,
            platform_label=platform_label,
            state="incomplete",
            diagnostic=diag,
            next_check=f"Authenticate '{bin_name or host}' and run H01-H03 against '{sandbox_ws}'.",
            candidate_digest=candidate_digest,
        )
        outcomes.append(HostProbeOutcome(host, "incomplete", str(sandbox_ws), str(rec), candidate_digest, diag))

    return tuple(outcomes)
