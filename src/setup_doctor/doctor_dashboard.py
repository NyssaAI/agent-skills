"""Responsibility: Unified Doctor Dashboard shared view-model, narrow Markdown renderer, and host drift repair runner.
Public interface:
+-- PLUGIN_BUNDLE_ROOT
+-- build_doctor_viewmodel()
+-- detect_project_root(cwd)
+-- render_doctor_markdown(vm)
`-- repair_host_drift()
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import shutil

from host_doctor.doctor import diagnose_hosts, report_to_dict as host_report_to_dict
from package_manager.host_inventory import resolve_installed_host_plugin_dir
from package_manager.lockfile import PackageLockEntry, compute_tree_sha256, load_lockfile, save_lockfile
from package_manager.skill_toggles import apply_skill_projection_for_package, snapshot_package_to_store
from manage_vault.validator import validate_vault
from manage_vault.vault_schema import resolve_role_path
from manage_vault.vaults_namespace import resolve_active_vault
from telemetry.otel_config import inspect_otel_status
from writing_voice.config import resolve_profile_bundle

PLUGIN_BUNDLE_ROOT = Path(__file__).resolve().parents[2]


def detect_project_root(cwd: Path | None = None) -> Path | None:
    """Detect the active Git project root from cwd without mistaking installed plugin dirs for a project."""
    start = (cwd or Path.cwd()).resolve()
    for directory in (start, *start.parents):
        if (directory / ".git").exists():
            return directory
    return None


def _resolve_configured_vault(user_home: Path, repo_root: Path) -> Path | None:
    for root in (repo_root, user_home):
        cfg = root / ".nyssa-ai" / "agent-skills" / "config.json"
        if not cfg.is_file():
            continue
        try:
            loaded: object = json.loads(cfg.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(loaded, dict):
            pv = loaded.get("paraVault")
            if isinstance(pv, dict) and isinstance(pv.get("vaultRoot"), str) and pv["vaultRoot"].strip():
                return Path(pv["vaultRoot"]).expanduser().resolve()
    return None


def _host_install_target(user_home: Path, host_name: str, target_workspace: Path | None) -> tuple[Path, str]:
    if host_name == "antigravity":
        dst = (
            target_workspace / ".agents" / "plugins" / "agent-skills"
            if target_workspace is not None
            else user_home / ".gemini" / "config" / "plugins" / "agent-skills"
        )
        return dst, "antigravity"
    if host_name == "hermes":
        dst = (
            target_workspace / ".hermes" / "plugins" / "agent-skills"
            if target_workspace is not None
            else user_home / ".hermes" / "plugins" / "agent-skills"
        )
        return dst, "hermes"
    if host_name == "copilot":
        return user_home / ".agents" / "plugins" / "agent-skills", "portable"
    if host_name in {"claude-code", "codex"} and target_workspace is None:
        resolved = resolve_installed_host_plugin_dir(user_home, host_name, "agent-skills")
        if resolved is not None:
            return resolved, "portable"
    folder_map = {"claude-code": ".claude", "codex": ".codex", "openclaw": ".openclaw", "cursor": ".cursor"}
    dot = folder_map.get(host_name, f".{host_name}")
    return user_home / dot / "plugins" / "agent-skills", "portable"


def build_doctor_viewmodel(
    *,
    repo_root: Path,
    user_home: Path,
    vault_root: Path | None = None,
    target_workspace: Path | None = None,
) -> dict[str, object]:
    """Build the shared Tab 1 Doctor view-model consumed by both the Web Console and --json CLI."""
    resolved_repo = repo_root.resolve()
    resolved_home = user_home.resolve()
    bundle_source = resolved_repo if (resolved_repo / "skills" / "manage-file-operations" / "SKILL.md").is_file() else PLUGIN_BUNDLE_ROOT
    detected_proj = resolved_repo if (resolved_repo / ".git").exists() else detect_project_root(resolved_repo)
    binding = resolve_active_vault(
        user_home=resolved_home,
        repo_root=detected_proj or resolved_repo,
        explicit_vault_root=vault_root,
    )
    active_vault = binding.vault_root

    host_rep = diagnose_hosts(
        repo_root=bundle_source,
        user_home=resolved_home,
        target_workspace=target_workspace,
        vault_root=active_vault,
    )
    host_dict = host_report_to_dict(host_rep)

    vault_info: dict[str, object] = {
        "configured": active_vault is not None and active_vault.is_dir(),
        "path": str(active_vault) if active_vault is not None else "(not configured)",
        "preset": binding.preset,
        "source": binding.source,
        "passed": True,
        "error_count": 0,
        "warning_count": 0,
        "case_warning_count": 0,
        "moc_count": 0,
        "inbox_count": 0,
    }
    if active_vault is not None and active_vault.is_dir():
        v_rep = validate_vault(active_vault, layout=binding.layout)
        mocs = list(active_vault.rglob("0[01]-*-index.md"))
        inbox_rel = resolve_role_path(binding.layout, "inbox") or "inbox"
        inbox_dir = active_vault / inbox_rel
        inbox_items = [p for p in inbox_dir.iterdir() if p.is_file() and not p.name.startswith(".")] if inbox_dir.is_dir() else []
        case_warns = sum(1 for f in v_rep.findings if f.rule_id == "VAULT-FOLDER-CASE")
        vault_info = {
            "configured": True,
            "path": str(active_vault),
            "preset": binding.preset,
            "source": binding.source,
            "passed": v_rep.passed,
            "error_count": v_rep.error_count,
            "warning_count": v_rep.warning_count,
            "case_warning_count": case_warns,
            "moc_count": len(mocs),
            "inbox_count": len(inbox_items),
        }

    voice_res = resolve_profile_bundle(repo_root=resolved_repo, user_home=resolved_home)
    otel_info = inspect_otel_status(resolved_home, repo_root=resolved_repo)

    drift_hosts = [h for h in host_rep.hosts if not h.healthy]
    has_root_errors = any(f.severity == "error" for f in host_rep.root_findings)
    has_root_warnings = any(f.severity == "warning" for f in host_rep.root_findings)
    if has_root_errors or (bool(vault_info["configured"]) and not bool(vault_info["passed"])):
        overall = "ERR"
    elif drift_hosts or has_root_warnings or bool(voice_res.get("is_default_fallback")):
        overall = "WARN"
    else:
        overall = "OK"

    scopes: dict[str, object] = {
        "global": {"path": str(resolved_home / ".nyssa-ai"), "status": "OK"},
        "project": {
            "path": str(detected_proj) if detected_proj is not None else "(no active Git project in cwd)",
            "detected": detected_proj is not None,
            "status": "ERR" if has_root_errors else "OK",
        },
        "vault": {"path": str(vault_info["path"]), "status": "OK" if bool(vault_info["passed"]) else "ERR"},
        "guardrails": {
            "runtime": str(resolved_home / ".nyssa-ai" / "agent-skills" / "runtime"),
            "plugin_readonly": True,
            "status": "ERR" if has_root_errors else "OK",
        },
    }

    diffs: dict[str, list[str]] = {}
    for h in host_rep.hosts:
        target_dir, bundle_kind = _host_install_target(resolved_home, h.host, target_workspace)
        diffs[h.host] = [
            f"Target: {target_dir} (bundle: {bundle_kind})",
            f"- \"version\": \"{h.installed_version or 'absent'}\"",
            f"+ \"version\": \"{host_rep.expected_version}\"",
            "+ \"hooks\": SessionStart + Stop (otel-turn-exporter.py)",
            "0 existing user-authored host settings removed.",
        ]

    return {
        "version": host_rep.expected_version,
        "overall_status": overall,
        "drift_count": len(drift_hosts),
        "scopes": scopes,
        "hosts": host_dict["hosts"],
        "root_findings": host_dict["root_findings"],
        "vault": vault_info,
        "voice": {
            "scope": voice_res.get("scope"),
            "is_default_fallback": bool(voice_res.get("is_default_fallback")),
            "valid": bool(voice_res.get("valid")),
        },
        "telemetry": otel_info,
        "repair_diffs": diffs,
    }


def _fallback_installed_bundle_packages(bundle_root: Path) -> dict[str, tuple[str, dict[str, bytes]]]:
    shared: dict[str, bytes] = {}
    for folder in ("skills", "src", "rules", "hooks"):
        base = bundle_root / folder
        if not base.is_dir():
            continue
        for fpath in sorted(base.rglob("*")):
            if fpath.is_file() and "__pycache__" not in fpath.parts and fpath.suffix != ".pyc":
                shared[fpath.relative_to(bundle_root).as_posix()] = fpath.read_bytes()
    if (bundle_root / "plugin.json").is_file():
        shared["plugin.json"] = (bundle_root / "plugin.json").read_bytes()
    agy_map = dict(shared)
    if (bundle_root / "hooks.json").is_file():
        agy_map["hooks.json"] = (bundle_root / "hooks.json").read_bytes()
    return {
        "portable": ("portable-plugin", dict(shared)),
        "antigravity": ("antigravity-plugin", agy_map),
        "hermes": ("hermes-plugin", dict(shared)),
    }


def repair_host_drift(
    *,
    repo_root: Path,
    user_home: Path,
    host: str | None = None,
    target_workspace: Path | None = None,
) -> dict[str, object]:
    """Back up drifted host files into Global runtime/backups/ and sync staged plugin bundle."""
    resolved_repo = repo_root.resolve()
    bundle_source = resolved_repo if (resolved_repo / "skills" / "manage-file-operations" / "SKILL.md").is_file() else PLUGIN_BUNDLE_ROOT
    resolved_home = user_home.resolve()
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_root = resolved_home / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "doctor" / ts
    backup_root.mkdir(parents=True, exist_ok=True)

    assemble_script = bundle_source / "scripts" / "assemble.py"
    packages: dict[str, tuple[str, dict[str, bytes]]]
    if assemble_script.is_file():
        spec = importlib.util.spec_from_file_location("agent_skills_assemble_repair", assemble_script)
        if spec is None or spec.loader is None:
            return {"passed": False, "backup_dir": str(backup_root), "repaired_hosts": [], "error": "Invalid scripts/assemble.py"}
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        packages = mod.build_packages()
    else:
        packages = _fallback_installed_bundle_packages(bundle_source)

    rep = diagnose_hosts(repo_root=bundle_source, user_home=resolved_home, target_workspace=target_workspace)
    repaired: list[str] = []
    for entry in rep.hosts:
        if host is not None and entry.host != host:
            continue
        if entry.healthy and host is None:
            continue
        target_dir, bundle_name = _host_install_target(resolved_home, entry.host, target_workspace)
        _, file_map = packages[bundle_name]
        if target_dir.exists():
            shutil.copytree(target_dir, backup_root / entry.host, dirs_exist_ok=True)
            for dirpath, _, filenames in os.walk(target_dir, topdown=False):
                cur = Path(dirpath)
                for fn in filenames:
                    rel_cur = (cur / fn).relative_to(target_dir).as_posix()
                    if rel_cur not in file_map:
                        (cur / fn).unlink()
                if cur != target_dir and not any(cur.iterdir()):
                    cur.rmdir()
        for rel_file, raw_bytes in file_map.items():
            out_path = target_dir / rel_file
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(raw_bytes)
        repaired.append(entry.host)

    if repaired and target_workspace is None:
        locks = load_lockfile(resolved_home)
        prev = locks.get("agent-skills")
        h_digests = dict(prev.host_digests) if prev is not None else {}
        for h_done in repaired:
            h_dir, _ = _host_install_target(resolved_home, h_done, None)
            h_digests[h_done] = compute_tree_sha256(h_dir)
        all_hosts = tuple(sorted(h_digests.keys()))
        locks["agent-skills"] = PackageLockEntry(
            name="agent-skills",
            version=rep.expected_version,
            source=f"local:{bundle_source.as_posix()}",
            sha256=compute_tree_sha256(bundle_source / "skills"),
            pinned=prev.pinned if prev is not None else False,
            hosts=all_hosts,
            installed_at=datetime.now(timezone.utc).isoformat(),
            host_digests=h_digests,
        )
        save_lockfile(resolved_home, locks)
        snapshot_package_to_store(bundle_source, scope_root=resolved_home, package_name="agent-skills", version=rep.expected_version)
        apply_skill_projection_for_package(user_home=resolved_home, package_name="agent-skills", version=rep.expected_version, repo_root=bundle_source)

    return {"passed": True, "backup_dir": str(backup_root), "repaired_hosts": repaired}


def render_doctor_markdown(vm: Mapping[str, object]) -> str:
    """Render a compact <=100-col Markdown Doctor summary for apm.py doctor."""
    tel = vm.get("telemetry") if isinstance(vm.get("telemetry"), Mapping) else {}
    vault = vm.get("vault") if isinstance(vm.get("vault"), Mapping) else {}
    voice = vm.get("voice") if isinstance(vm.get("voice"), Mapping) else {}
    lines = [
        f"**Agent-Skills Doctor:** `{vm.get('overall_status', 'OK')}` (`v{vm.get('version', '0.0.0')}`) | **Drift:** `{vm.get('drift_count', 0)}` | **Telemetry:** `{'ON' if tel.get('configured') else 'OFF'}`",
        "",
        "| Host | Installed | Version | Hook Delivery | Healthy |",
        "| :--- | :---: | :---: | :--- | :---: |",
    ]
    hosts = vm.get("hosts")
    if isinstance(hosts, list):
        for h in hosts:
            if isinstance(h, Mapping):
                lines.append(
                    f"| `{h.get('host', '')}` | `{'yes' if h.get('installed') else '-'}` | "
                    f"`{h.get('installed_version') or '-'}` | `{h.get('hook_delivery', '-')}` | "
                    f"`{'OK' if h.get('healthy') else 'DRIFT'}` |"
                )
    lines.append("")
    lines.append(
        f"**Vault:** `{vault.get('path', '(unset)')}` (`{vault.get('preset', '-')}`) · "
        f"**Voice:** `{voice.get('scope', 'default')}` · **Otel:** `{tel.get('auth_source', 'none')}`"
    )
    return "\n".join(lines)
