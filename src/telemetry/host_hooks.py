"""Responsibility: Non-destructively wire and roll back cross-host telemetry hooks and native OTel flags with zero plaintext secrets.
Public interface:
+-- apply_host_telemetry_hooks()
+-- inspect_host_telemetry_hooks()
+-- preview_host_telemetry_hooks()
`-- rollback_host_telemetry_hooks()
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
import difflib
import json
from pathlib import Path
import re
import shutil

from package_manager.host_inventory import resolve_installed_host_plugin_dir
from package_manager.host_merger import host_plugin_dir
from package_manager.lockfile import PackageLockEntry, compute_tree_sha256, load_lockfile, save_lockfile

SUPPORTED_TELEMETRY_HOSTS: tuple[str, ...] = (
    "antigravity",
    "claude-code",
    "codex",
    "copilot",
    "cursor",
    "hermes",
)
_TAG_KEY = "_nyssa_telemetry"
_CODEX_BEGIN = "# nyssa-telemetry:begin"
_CODEX_END = "# nyssa-telemetry:end"


def _build_claude_updated(existing_text: str, exporter_cmd: str, enable_native_otel: bool) -> str:
    doc: dict[str, object] = {}
    if existing_text.strip():
        try:
            loaded: object = json.loads(existing_text)
            if isinstance(loaded, dict):
                doc = {str(k): v for k, v in loaded.items()}
        except json.JSONDecodeError:
            doc = {}

    raw_hooks = doc.get("hooks")
    hooks_map: dict[str, object] = {str(k): v for k, v in raw_hooks.items()} if isinstance(raw_hooks, dict) else {}
    for event_name in ("Stop", "SessionEnd"):
        cur = hooks_map.get(event_name)
        kept = [x for x in (cur if isinstance(cur, list) else []) if not (isinstance(x, dict) and x.get(_TAG_KEY))]
        kept.append({"type": "command", "command": exporter_cmd, "timeout": 15, _TAG_KEY: True})
        hooks_map[event_name] = kept
    doc["hooks"] = hooks_map

    if enable_native_otel:
        raw_env = doc.get("env")
        env_map: dict[str, object] = {str(k): v for k, v in raw_env.items()} if isinstance(raw_env, dict) else {}
        env_map["CLAUDE_CODE_ENABLE_TELEMETRY"] = "1"
        doc["env"] = env_map
    return json.dumps(doc, indent=2) + "\n"


def _build_codex_updated(existing_text: str, exporter_cmd: str, enable_native_otel: bool) -> str:
    pattern = re.compile(rf"\n?{re.escape(_CODEX_BEGIN)}.*?{re.escape(_CODEX_END)}\n?", re.S)
    cleaned = pattern.sub("\n", existing_text).rstrip()
    otel_lines = [
        _CODEX_BEGIN,
        "[nyssa_telemetry]",
        "enabled = true",
        f'stop_hook = {json.dumps(exporter_cmd)}',
    ]
    if enable_native_otel:
        otel_lines.extend(["native_otel_bridge = true"])
    otel_lines.append(_CODEX_END)
    merged = (cleaned + "\n\n" + "\n".join(otel_lines) + "\n").lstrip("\n")
    return merged


def _build_json_hooks_updated(existing_text: str, exporter_cmd: str, root_key: str | None) -> str:
    doc: dict[str, object] = {}
    if existing_text.strip():
        try:
            loaded: object = json.loads(existing_text)
            if isinstance(loaded, dict):
                doc = {str(k): v for k, v in loaded.items()}
        except json.JSONDecodeError:
            doc = {}

    container: dict[str, object]
    if root_key is not None:
        sub = doc.get(root_key)
        container = {str(k): v for k, v in sub.items()} if isinstance(sub, dict) else {}
    else:
        sub = doc.get("hooks")
        container = {str(k): v for k, v in sub.items()} if isinstance(sub, dict) else {}

    for ev in ("Stop", "SessionEnd"):
        cur = container.get(ev)
        kept = [x for x in (cur if isinstance(cur, list) else []) if not (isinstance(x, dict) and x.get(_TAG_KEY))]
        kept.append({"type": "command", "command": exporter_cmd, "timeout": 15, _TAG_KEY: True})
        container[ev] = kept

    if root_key is not None:
        doc[root_key] = container
    else:
        doc["hooks"] = container
    return json.dumps(doc, indent=2) + "\n"


def _build_antigravity_hooks_updated(existing_text: str) -> str:
    doc: dict[str, object] = {}
    if existing_text.strip():
        try:
            loaded: object = json.loads(existing_text)
            if isinstance(loaded, dict):
                doc = {str(k): v for k, v in loaded.items()}
        except json.JSONDecodeError:
            doc = {}
    doc["agent-skills-telemetry"] = {
        "Stop": [
            {
                "type": "command",
                "command": 'python "./hooks/otel-turn-exporter.py"',
                "timeout": 15,
            }
        ]
    }
    return json.dumps(doc, indent=2) + "\n"


def _target_for_host(user_home: Path, host: str, exporter_script: Path, enable_native_otel: bool) -> tuple[Path, str]:
    cmd = f'python "{exporter_script.resolve()}"'
    home = user_home.resolve()
    if host == "claude-code":
        p = home / ".claude" / "settings.json"
        old = p.read_text(encoding="utf-8") if p.is_file() else ""
        return p, _build_claude_updated(old, cmd, enable_native_otel)
    if host == "codex":
        p = home / ".codex" / "config.toml"
        old = p.read_text(encoding="utf-8") if p.is_file() else ""
        return p, _build_codex_updated(old, cmd, enable_native_otel)
    if host == "antigravity":
        p = home / ".gemini" / "config" / "plugins" / "agent-skills" / "hooks.json"
        old = p.read_text(encoding="utf-8") if p.is_file() else ""
        return p, _build_antigravity_hooks_updated(old)
    if host == "cursor":
        p = home / ".cursor" / "hooks.json"
        old = p.read_text(encoding="utf-8") if p.is_file() else ""
        return p, _build_json_hooks_updated(old, cmd, root_key=None)
    p = home / ".hermes" / "plugins" / "agent-skills" / "telemetry-bridge.json"
    return p, json.dumps({"enabled": True, "exporter_command": cmd, _TAG_KEY: True}, indent=2) + "\n"


def preview_host_telemetry_hooks(
    *,
    user_home: Path,
    hosts: Sequence[str],
    exporter_script: Path,
    enable_native_otel: bool = True,
) -> dict[str, object]:
    """Generate unified diffs for wiring telemetry hooks across hosts without mutating disk."""
    diffs: dict[str, str] = {}
    for host in hosts:
        if host not in SUPPORTED_TELEMETRY_HOSTS:
            continue
        target_path, new_text = _target_for_host(user_home, host, exporter_script, enable_native_otel)
        old_text = target_path.read_text(encoding="utf-8") if target_path.is_file() else ""
        diff_str = "".join(
            difflib.unified_diff(
                old_text.splitlines(keepends=True),
                new_text.splitlines(keepends=True),
                fromfile=f"a/{target_path.name}",
                tofile=f"b/{target_path.name}",
            )
        )
        diffs[host] = diff_str or "(already up to date)"
    return {"hosts": list(diffs.keys()), "diffs": diffs}


def _refresh_agent_skills_lock_digests(user_home: Path) -> None:
    locks = load_lockfile(user_home)
    cur = locks.get("agent-skills")
    if cur is None:
        return
    updated_digests = dict(cur.host_digests)
    for host in cur.hosts:
        dst = host_plugin_dir(user_home, host, "agent-skills", is_project_scope=False)
        if dst.is_dir():
            updated_digests[host] = compute_tree_sha256(dst)
    locks["agent-skills"] = PackageLockEntry(
        name=cur.name,
        version=cur.version,
        source=cur.source,
        sha256=cur.sha256,
        pinned=cur.pinned,
        hosts=cur.hosts,
        installed_at=cur.installed_at,
        host_digests=updated_digests,
    )
    save_lockfile(user_home, locks)


def apply_host_telemetry_hooks(
    *,
    user_home: Path,
    hosts: Sequence[str],
    exporter_script: Path,
    enable_native_otel: bool = True,
    op_id: str | None = None,
) -> dict[str, object]:
    """Back up existing host config files into Global runtime/backups/ and wire telemetry hooks."""
    resolved_home = user_home.resolve()
    run_id = op_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = resolved_home / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "telemetry-hooks" / run_id
    backup_dir.mkdir(parents=True, exist_ok=True)

    restore_records: list[dict[str, object]] = []
    wired_hosts: list[str] = []

    for host in hosts:
        if host not in SUPPORTED_TELEMETRY_HOSTS:
            continue
        target_path, new_text = _target_for_host(resolved_home, host, exporter_script, enable_native_otel)
        existed = target_path.is_file()
        bak_file = backup_dir / f"{host}-{target_path.name}"
        if existed:
            shutil.copy2(target_path, bak_file)
        restore_records.append(
            {
                "host": host,
                "target": str(target_path),
                "existed": existed,
                "backup": str(bak_file) if existed else None,
            }
        )
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(new_text, encoding="utf-8")
        wired_hosts.append(host)

    (backup_dir / "manifest.json").write_text(json.dumps(restore_records, indent=2) + "\n", encoding="utf-8")
    _refresh_agent_skills_lock_digests(resolved_home)
    return {
        "passed": True,
        "op_id": run_id,
        "backup_dir": str(backup_dir),
        "wired_hosts": wired_hosts,
    }


def rollback_host_telemetry_hooks(*, user_home: Path, op_id: str) -> dict[str, object]:
    """Restore exact pre-hook host configuration files from backup op_id."""
    backup_dir = user_home.resolve() / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "telemetry-hooks" / op_id
    manifest = backup_dir / "manifest.json"
    if not manifest.is_file():
        return {"passed": False, "error": f"Hook backup '{op_id}' not found."}
    loaded: object = json.loads(manifest.read_text(encoding="utf-8"))
    restored: list[str] = []
    if isinstance(loaded, list):
        for entry in loaded:
            if not isinstance(entry, dict):
                continue
            target = Path(str(entry.get("target", "")))
            existed = bool(entry.get("existed", False))
            bak_str = entry.get("backup")
            if existed and isinstance(bak_str, str) and Path(bak_str).is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(Path(bak_str), target)
                restored.append(str(target))
            elif not existed and target.is_file():
                target.unlink()
                restored.append(str(target))
    _refresh_agent_skills_lock_digests(user_home.resolve())
    return {"passed": True, "op_id": op_id, "restored": restored}


def inspect_host_telemetry_hooks(*, user_home: Path) -> dict[str, object]:
    """Inspect which AI coding hosts currently have NyssaAI telemetry hooks wired."""
    home = user_home.resolve()
    checks: list[dict[str, object]] = []
    targets = [
        ("antigravity", home / ".gemini" / "config" / "plugins" / "agent-skills" / "hooks.json", "Start/Stop/End", "n/a"),
        ("claude-code", home / ".claude" / "settings.json", "Start/Tool/Stop", "[ON]"),
        ("codex", home / ".codex" / "config.toml", "Start/Stop", "[ON]"),
        ("copilot", home / ".agents" / "plugins" / "agent-skills" / "hooks" / "hooks.json", "Stop/End", "n/a"),
        ("cursor", home / ".cursor" / "hooks.json", "PostTool/Stop", "n/a"),
        ("hermes", home / ".hermes" / "plugins" / "agent-skills" / "telemetry-bridge.json", "Plugin Bridge", "n/a"),
    ]
    for host_name, cfg_file, events_label, native_label in targets:
        active = False
        matched_path = cfg_file
        candidates = [cfg_file]
        p_dir = resolve_installed_host_plugin_dir(home, host_name, "agent-skills")
        if p_dir is not None:
            native_hf = (p_dir / "hooks.json") if host_name == "antigravity" else (p_dir / "hooks" / "hooks.json")
            if native_hf not in candidates:
                candidates.insert(0, native_hf)
        for cand in candidates:
            if not cand.is_file():
                continue
            txt = cand.read_text(encoding="utf-8", errors="ignore")
            if (_TAG_KEY in txt) or (_CODEX_BEGIN in txt) or ("agent-skills-telemetry" in txt) or ("otel-turn-exporter.py" in txt):
                active = True
                matched_path = cand
                break
        checks.append(
            {
                "host": host_name,
                "config_path": str(matched_path),
                "events": events_label if active else "--",
                "native_otel": native_label if active else "[OFF]",
                "wired": active,
            }
        )
    return {"hosts": checks}
