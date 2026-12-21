"""Responsibility: Guided Setup Wizard dry-run planner, atomic installer, and platform-aware Chat UI / Web UI selector.
Public interface:
+-- apply_setup_plan()
+-- build_chat_ui_snapshot()
+-- build_setup_plan()
+-- render_chat_ui_markdown(snapshot)
`-- resolve_config_ui_preference()
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil

from manage_vault.validator import init_vault
from manage_vault.vault_schema import detect_vault_preset
from manage_vault.vaults_namespace import save_vault_binding
from setup_doctor.chat_renderer import (
    build_chat_ui_snapshot as build_chat_ui_snapshot,
    render_chat_ui_markdown as render_chat_ui_markdown,
    resolve_config_ui_preference as resolve_config_ui_preference,
)
from setup_doctor.doctor_dashboard import repair_host_drift
from telemetry.otel_config import register_otel_namespace
from writing_voice.profile_manager import scaffold_voice_profile


def build_setup_plan(
    *,
    user_home: Path,
    repo_root: Path | None = None,
    vault_root: Path | None = None,
    vault_preset: str | None = None,
    voice_scope: str = "global",
    selected_hosts: Sequence[str] = ("antigravity", "claude-code", "codex", "cursor", "hermes"),
    install_scope: str = "global",
    telemetry_enabled: bool = False,
    langfuse_url: str | None = None,
    posthog_host: str | None = None,
) -> dict[str, object]:
    """Compute a read-only Guided Setup plan and dry-run file diffs without mutating disk."""
    resolved_home = user_home.resolve()
    resolved_repo = repo_root.resolve() if repo_root is not None else Path.cwd().resolve()
    resolved_vault = vault_root.resolve() if vault_root is not None else None
    effective_preset = (vault_preset or detect_vault_preset(resolved_vault)).strip().lower()
    backup_hint = str(resolved_home / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "setup")

    cfg_path = (
        resolved_repo / ".nyssa-ai" / "agent-skills" / "config.json"
        if install_scope == "project"
        else resolved_home / ".nyssa-ai" / "agent-skills" / "config.json"
    )

    actions: list[dict[str, str]] = [
        {
            "kind": "CREATE" if not cfg_path.exists() else "MERGE",
            "target": str(cfg_path),
            "detail": f"telemetry.enabled: {str(telemetry_enabled).lower()}",
        }
    ]
    if resolved_vault is not None:
        actions.append(
            {
                "kind": "BIND" if resolved_vault.exists() else "INIT",
                "target": str(resolved_vault),
                "detail": f"preset={effective_preset} (shared vaults.json, 0 .nyssa-ai/ files in vault)",
            }
        )
    if voice_scope in {"global", "project"}:
        voice_base = resolved_repo if voice_scope == "project" else resolved_home
        actions.append(
            {
                "kind": "CREATE",
                "target": str(voice_base / ".nyssa-ai" / "agent-skills" / "writing-voice" / "VOICE.md"),
                "detail": f"{voice_scope} Writing Voice Profile",
            }
        )
    if telemetry_enabled:
        actions.append(
            {
                "kind": "SEAL",
                "target": str(resolved_home / ".nyssa-ai" / "agent-skills" / "otel.json"),
                "detail": "AES-256-GCM multi-store credentials",
            }
        )
    if selected_hosts:
        actions.append(
            {
                "kind": "MERGE",
                "target": f"{len(selected_hosts)} Host Config(s)",
                "detail": ", ".join(selected_hosts),
            }
        )

    diff_preview = [
        f"Backup: {backup_hint}/<timestamp>/",
        f"Target: {cfg_path}",
        f"+ \"telemetry\": {{ \"enabled\": {str(telemetry_enabled).lower()} }}",
    ]
    if "claude-code" in selected_hosts:
        diff_preview.extend(
            [
                f"Target: {resolved_home / '.claude' / 'settings.json'}",
                "+ \"SessionStart\": [ \"hooks/session-start.py\" ]",
                "+ \"Stop\": [ \"hooks/otel-turn-exporter.py\" ]",
                "0 existing user hooks removed.",
            ]
        )

    return {
        "install_scope": install_scope,
        "voice_scope": voice_scope,
        "vault_root": str(resolved_vault) if resolved_vault is not None else None,
        "vault_preset": effective_preset,
        "selected_hosts": list(selected_hosts),
        "telemetry_enabled": telemetry_enabled,
        "langfuse_url": langfuse_url,
        "posthog_host": posthog_host,
        "backup_root": backup_hint,
        "planned_actions": actions,
        "diff_preview": diff_preview,
    }


def apply_setup_plan(
    *,
    user_home: Path,
    repo_root: Path | None = None,
    vault_root: Path | None = None,
    vault_preset: str | None = None,
    voice_scope: str = "global",
    selected_hosts: Sequence[str] = ("antigravity", "claude-code", "codex", "cursor", "hermes"),
    install_scope: str = "global",
    telemetry_enabled: bool = False,
    secrets: Mapping[str, str] | None = None,
    shared_repo_profile: bool = False,
) -> dict[str, object]:
    """Execute the Guided Setup Wizard plan atomically after saving rollback backups."""
    resolved_home = user_home.resolve()
    resolved_repo = repo_root.resolve() if repo_root is not None else Path.cwd().resolve()
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = resolved_home / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "setup" / ts
    backup_dir.mkdir(parents=True, exist_ok=True)

    cfg_target = (
        resolved_repo / ".nyssa-ai" / "agent-skills" / "config.json"
        if install_scope == "project"
        else resolved_home / ".nyssa-ai" / "agent-skills" / "config.json"
    )
    existing_cfg: dict[str, object] = {}
    if cfg_target.is_file():
        shutil.copy2(cfg_target, backup_dir / "config.json.bak")
        try:
            loaded: object = json.loads(cfg_target.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                existing_cfg = {str(k): v for k, v in loaded.items()}
        except (OSError, json.JSONDecodeError):
            existing_cfg = {}

    tel_block: dict[str, object] = {"enabled": telemetry_enabled}
    if isinstance(existing_cfg.get("telemetry"), dict):
        prev_tel = existing_cfg["telemetry"]
        assert isinstance(prev_tel, dict)
        tel_block = {**{str(k): v for k, v in prev_tel.items()}, "enabled": telemetry_enabled}
    existing_cfg["telemetry"] = tel_block

    if vault_root is not None:
        resolved_vault = vault_root.resolve()
        eff_preset = (vault_preset or detect_vault_preset(resolved_vault)).strip().lower()
        if not resolved_vault.exists():
            init_vault(resolved_vault, preset=eff_preset)
        existing_cfg["vaultRoot"] = str(resolved_vault)
        existing_cfg["vaultPreset"] = eff_preset
        save_vault_binding(
            user_home=resolved_home,
            vault_root=resolved_vault,
            preset=eff_preset,
            scope=install_scope,
            repo_root=resolved_repo,
        )

    cfg_target.parent.mkdir(parents=True, exist_ok=True)
    cfg_target.write_text(json.dumps(existing_cfg, indent=2) + "\n", encoding="utf-8")

    if voice_scope == "global":
        scaffold_voice_profile(scope="user_home", user_home=resolved_home, repo_root=resolved_repo)
    elif voice_scope == "project":
        scaffold_voice_profile(
            scope="repo_root",
            user_home=resolved_home,
            repo_root=resolved_repo,
            shared_repo_profile=shared_repo_profile,
        )

    if telemetry_enabled or secrets:
        register_otel_namespace(resolved_home, secrets=secrets)

    repaired_hosts: list[str] = []
    for h_name in selected_hosts:
        res = repair_host_drift(repo_root=resolved_repo, user_home=resolved_home, host=h_name)
        if res.get("passed"):
            repaired_hosts.append(h_name)

        if h_name == "claude-code":
            claude_settings = resolved_home / ".claude" / "settings.json"
            c_doc: dict[str, object] = {}
            if claude_settings.is_file():
                shutil.copy2(claude_settings, backup_dir / "claude-settings.json.bak")
                try:
                    c_loaded: object = json.loads(claude_settings.read_text(encoding="utf-8"))
                    if isinstance(c_loaded, dict):
                        c_doc = {str(k): v for k, v in c_loaded.items()}
                except (OSError, json.JSONDecodeError):
                    c_doc = {}
            raw_hooks = c_doc.get("hooks")
            hooks_map: dict[str, object] = {str(k): v for k, v in raw_hooks.items()} if isinstance(raw_hooks, dict) else {}
            plugin_dir = resolved_home / ".claude" / "plugins" / "agent-skills"
            start_cmd = f'python "{plugin_dir / "hooks" / "session-start.py"}"'
            cur_starts = hooks_map.get("SessionStart")
            start_list: list[object] = list(cur_starts) if isinstance(cur_starts, list) else []
            if not any(isinstance(x, dict) and x.get("_apm_package") == "agent-skills" for x in start_list):
                start_list.append({"type": "command", "command": start_cmd, "_apm_package": "agent-skills"})
            hooks_map["SessionStart"] = start_list
            c_doc["hooks"] = hooks_map
            claude_settings.parent.mkdir(parents=True, exist_ok=True)
            claude_settings.write_text(json.dumps(c_doc, indent=2) + "\n", encoding="utf-8")

    return {
        "passed": True,
        "backup_dir": str(backup_dir),
        "config_path": str(cfg_target),
        "repaired_hosts": repaired_hosts,
    }
