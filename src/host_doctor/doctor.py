"""Responsibility: Diagnose installed harness-adapter health, startup hook wiring, and Three-Scope isolation across target hosts.
Public interface:
+-- diagnose_hosts()
+-- main(argv)
`-- report_to_dict(report)
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import asdict
import json
from pathlib import Path
import re

from host_doctor.host_finding import HostDoctorReport, HostHealthEntry, ScopeFinding
from package_manager.host_inventory import resolve_installed_host_plugin_dir

_FORBIDDEN_REPO_TREES = (".agents", ".hermes", "artifacts")


def _read_expected_version(repo_root: Path) -> str:
    manifest = repo_root / "plugin.json"
    if manifest.is_file():
        loaded: object = json.loads(manifest.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            ver = loaded.get("version")
            if isinstance(ver, str):
                return ver
    return "0.0.0"


def _read_json_version(path: Path) -> str | None:
    if not path.is_file():
        return None
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if isinstance(loaded, dict):
        ver = loaded.get("version")
        if isinstance(ver, str):
            return ver
    return None


def _read_yaml_version(path: Path) -> str | None:
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.search(r'^version:\s*["\']?([^"\'\r\n]+)["\']?', text, re.M)
    return match.group(1).strip() if match else None


def _inspect_antigravity(
    user_home: Path,
    target_workspace: Path | None,
    expected_version: str,
) -> HostHealthEntry:
    candidates: list[Path] = []
    if target_workspace is not None:
        candidates.append(target_workspace / ".agents" / "plugins" / "agent-skills")
    candidates.append(user_home / ".gemini" / "config" / "plugins" / "agent-skills")

    for root in candidates:
        ver = _read_json_version(root / "plugin.json")
        if ver is None:
            continue
        has_hook = (root / "hooks.json").is_file() and (root / "hooks" / "session-start.py").is_file()
        repairs: list[str] = []
        if ver != expected_version:
            repairs.append(f"Re-stage with `python scripts/assemble.py write` and copy `.temp/dist/antigravity/` to `{root}`.")
        if not has_hook:
            repairs.append(f"Restore `hooks.json` and `hooks/session-start.py` under `{root}`.")
        healthy = ver == expected_version and has_hook
        return HostHealthEntry(
            host="antigravity",
            installed=True,
            installed_version=ver,
            expected_version=expected_version,
            hook_delivery="session_start_active" if has_hook else "missing_or_outdated",
            healthy=healthy,
            repair_steps=tuple(repairs),
        )
    return HostHealthEntry(
        host="antigravity",
        installed=False,
        installed_version=None,
        expected_version=expected_version,
        hook_delivery="not_installed",
        healthy=True,
    )


def _inspect_portable_hook_host(
    host_name: str,
    roots: Sequence[Path],
    manifest_rel: str,
    expected_version: str,
    supports_session_start: bool,
) -> HostHealthEntry:
    for root in roots:
        ver = _read_json_version(root / manifest_rel) or _read_json_version(root / "plugin.json")
        if ver is None:
            continue
        repairs: list[str] = []
        if ver != expected_version:
            repairs.append(f"Update `{host_name}` package at `{root}` from `.temp/dist/portable/` to `{expected_version}`.")
        if not supports_session_start:
            return HostHealthEntry(
                host=host_name,
                installed=True,
                installed_version=ver,
                expected_version=expected_version,
                hook_delivery="on_demand_foundation",
                healthy=ver == expected_version,
                repair_steps=tuple(repairs),
            )
        has_hook = (root / "hooks" / "hooks.json").is_file() and (root / "hooks" / "session-start.py").is_file()
        if not has_hook:
            repairs.append(f"Restore `hooks/hooks.json` and `hooks/session-start.py` inside `{root}`.")
        return HostHealthEntry(
            host=host_name,
            installed=True,
            installed_version=ver,
            expected_version=expected_version,
            hook_delivery="session_start_active" if has_hook else "missing_or_outdated",
            healthy=(ver == expected_version and has_hook),
            repair_steps=tuple(repairs),
        )
    return HostHealthEntry(
        host=host_name,
        installed=False,
        installed_version=None,
        expected_version=expected_version,
        hook_delivery="not_installed",
        healthy=True,
    )


def _inspect_hermes(
    user_home: Path,
    target_workspace: Path | None,
    expected_version: str,
) -> HostHealthEntry:
    candidates: list[Path] = []
    if target_workspace is not None:
        candidates.append(target_workspace / ".hermes" / "plugins" / "agent-skills")
    candidates.append(user_home / ".hermes" / "plugins" / "agent-skills")
    for root in candidates:
        ver = _read_yaml_version(root / "plugin.yaml")
        if ver is None:
            continue
        has_init = (root / "__init__.py").is_file()
        repairs: list[str] = []
        if ver != expected_version:
            repairs.append(f"Copy staged `.temp/dist/hermes/` ({expected_version}) to `{root}`.")
        if not has_init:
            repairs.append(f"Restore `__init__.py` runtime registration inside `{root}`.")
        return HostHealthEntry(
            host="hermes",
            installed=True,
            installed_version=ver,
            expected_version=expected_version,
            hook_delivery="session_start_active" if has_init else "missing_or_outdated",
            healthy=(ver == expected_version and has_init),
            repair_steps=tuple(repairs),
        )
    return HostHealthEntry(
        host="hermes",
        installed=False,
        installed_version=None,
        expected_version=expected_version,
        hook_delivery="not_installed",
        healthy=True,
    )


def diagnose_hosts(
    *,
    repo_root: Path,
    user_home: Path,
    target_workspace: Path | None = None,
    vault_root: Path | None = None,
) -> HostDoctorReport:
    """Inspect installed host adapters and check Three-Scope isolation boundaries."""
    resolved_repo = repo_root.resolve()
    resolved_home = user_home.resolve()
    resolved_ws = target_workspace.resolve() if target_workspace is not None else None
    expected_version = _read_expected_version(resolved_repo)

    root_findings: list[ScopeFinding] = []
    for forbidden in _FORBIDDEN_REPO_TREES:
        bad = resolved_repo / forbidden
        if bad.exists():
            root_findings.append(
                ScopeFinding(
                    rule_id="ROOT-SELF-LOAD",
                    severity="error",
                    path=str(bad),
                    message=f"Forbidden self-loaded host directory '{forbidden}/' exists inside repo_root.",
                    repair_command=f"Remove '{bad}' and stage distributions under '.temp/dist/' via `python scripts/assemble.py write`.",
                )
            )

    if vault_root is not None:
        resolved_vault = vault_root.resolve()
        bad_nyssa = resolved_vault / ".nyssa-ai"
        if bad_nyssa.exists():
            root_findings.append(
                ScopeFinding(
                    rule_id="VAULT-NYSSA-POLLUTION",
                    severity="error",
                    path=str(bad_nyssa),
                    message="Forbidden '.nyssa-ai/' directory found inside vault_root.",
                    repair_command=f"Move configuration out of '{bad_nyssa}' into '{resolved_home / '.nyssa-ai'}'.",
                )
            )

    global_agents_lf = resolved_home / ".agents" / "skills" / "langfuse" / "SKILL.md"
    if global_agents_lf.is_file():
        for dup_rel in (".gemini/config/plugins/langfuse", ".claude/plugins/langfuse", ".codex/plugins/langfuse", ".cursor/plugins/langfuse"):
            dup_dir = resolved_home / dup_rel
            if (dup_dir / "skills" / "langfuse" / "SKILL.md").is_file():
                root_findings.append(
                    ScopeFinding(
                        rule_id="COMPANION-DUPLICATE-SKILL",
                        severity="warning",
                        path=str(dup_dir),
                        message="Duplicate APM 'langfuse' projection detected alongside global '~/.agents/skills/langfuse'.",
                        repair_command="Run `otel_traces.py dedupe-skills --json` to back up and prune duplicate projections.",
                    )
                )

    claude_roots = [resolved_home / ".claude" / "plugins" / "agent-skills"]
    codex_roots = [resolved_home / ".codex" / "plugins" / "agent-skills"]
    if resolved_ws is None:
        claude_hit = resolve_installed_host_plugin_dir(resolved_home, "claude-code", "agent-skills")
        if claude_hit is not None and claude_hit not in claude_roots:
            claude_roots.insert(0, claude_hit)
        codex_hit = resolve_installed_host_plugin_dir(resolved_home, "codex", "agent-skills")
        if codex_hit is not None and codex_hit not in codex_roots:
            codex_roots.insert(0, codex_hit)

    hosts = (
        _inspect_antigravity(resolved_home, resolved_ws, expected_version),
        _inspect_portable_hook_host(
            "claude-code",
            claude_roots,
            ".claude-plugin/plugin.json",
            expected_version,
            supports_session_start=True,
        ),
        _inspect_portable_hook_host(
            "codex",
            codex_roots,
            ".codex-plugin/plugin.json",
            expected_version,
            supports_session_start=True,
        ),
        _inspect_portable_hook_host(
            "copilot",
            [resolved_home / ".agents" / "plugins" / "agent-skills"] if resolved_ws is None else [],
            "plugin.json",
            expected_version,
            supports_session_start=True,
        ),
        _inspect_portable_hook_host(
            "openclaw",
            [resolved_home / ".openclaw" / "plugins" / "agent-skills"],
            "plugin.json",
            expected_version,
            supports_session_start=False,
        ),
        _inspect_hermes(resolved_home, resolved_ws, expected_version),
        _inspect_portable_hook_host(
            "cursor",
            [resolved_home / ".cursor" / "plugins" / "agent-skills"],
            ".cursor-plugin/plugin.json",
            expected_version,
            supports_session_start=False,
        ),
    )

    has_root_errors = any(f.severity == "error" for f in root_findings)
    passed = not has_root_errors and all(h.healthy for h in hosts)
    return HostDoctorReport(
        passed=passed,
        expected_version=expected_version,
        hosts=hosts,
        root_findings=tuple(root_findings),
    )


def report_to_dict(report: HostDoctorReport) -> dict[str, object]:
    """Serialize HostDoctorReport into a JSON-compatible dictionary."""
    return {
        "passed": report.passed,
        "expected_version": report.expected_version,
        "hosts": [asdict(h) for h in report.hosts],
        "root_findings": [asdict(f) for f in report.root_findings],
    }


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for diagnosing installed harness-adapter health."""
    parser = argparse.ArgumentParser(description="Diagnose installed agent-skills host health and Three-Scope boundaries.")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--user-home", type=Path, default=Path.home())
    parser.add_argument("--target-workspace", type=Path, default=None)
    parser.add_argument("--vault-root", type=Path, default=None)
    args = parser.parse_args(list(argv) if argv is not None else None)
    report = diagnose_hosts(
        repo_root=args.repo_root,
        user_home=args.user_home,
        target_workspace=args.target_workspace,
        vault_root=args.vault_root,
    )
    print(json.dumps(report_to_dict(report), indent=2))
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
