"""Responsibility: Non-destructively project and merge APM packages into target coding hosts with attribution and rollback backups.
Public interface:
+-- apply_host_merge()
+-- host_plugin_dir(scope_root, host, package_name)
+-- preview_host_merge()
+-- remove_host_package()
`-- rollback_host_merge()
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

from package_manager.lockfile import compute_tree_sha256

SUPPORTED_APM_HOSTS: tuple[str, ...] = (
    "antigravity",
    "claude-code",
    "codex",
    "copilot",
    "cursor",
    "openclaw",
    "hermes",
)
_EXCLUDED_COPY = frozenset({".git", ".temp", ".nyssa-ai", "__pycache__", ".pytest_cache", "test", "evals"})


def host_plugin_dir(
    scope_root: Path,
    host: str,
    package_name: str,
    *,
    is_project_scope: bool = False,
) -> Path:
    """Return the host-specific installation directory for package_name."""
    base = scope_root.resolve()
    if host == "antigravity":
        return (
            base / ".agents" / "plugins" / package_name
            if is_project_scope
            else base / ".gemini" / "config" / "plugins" / package_name
        )
    if host == "copilot":
        return base / ".agents" / "plugins" / package_name
    if host == "hermes":
        return base / ".hermes" / "plugins" / package_name
    dot_map = {
        "claude-code": ".claude",
        "codex": ".codex",
        "cursor": ".cursor",
        "openclaw": ".openclaw",
    }
    dot = dot_map.get(host, f".{host}")
    return base / dot / "plugins" / package_name


def _deduplicate_shared_baseline(dst: Path) -> None:
    """Prune duplicate rules/nyssa-baseline.md across dst.parent, keeping agent-skills as canonical owner."""
    rule = dst / "rules" / "nyssa-baseline.md"
    if not rule.is_file() or not dst.parent.is_dir():
        return
    target_hash = hashlib.sha256(rule.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    resolved_dst = dst.resolve()
    for sib in sorted(dst.parent.iterdir()):
        if not sib.is_dir() or sib.resolve() == resolved_dst:
            continue
        sib_rule = sib / "rules" / "nyssa-baseline.md"
        if sib_rule.is_file():
            sib_hash = hashlib.sha256(sib_rule.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            if sib_hash == target_hash:
                if dst.name == "agent-skills":
                    sib_rule.unlink()
                else:
                    rule.unlink()
                    return


def _read_package_manifest(package_dir: Path) -> dict[str, object]:
    p_json = package_dir / "plugin.json"
    if not p_json.is_file():
        return {"name": package_dir.name, "version": "0.1.0", "description": ""}
    loaded: object = json.loads(p_json.read_text(encoding="utf-8"))
    return {str(k): v for k, v in loaded.items()} if isinstance(loaded, dict) else {"name": package_dir.name, "version": "0.1.0"}


def _copy_clean_package_tree(src_dir: Path, dst_dir: Path) -> None:
    if dst_dir.exists():
        for dirpath, _, filenames in os.walk(dst_dir, topdown=False):
            cur = Path(dirpath)
            for fn in filenames:
                (cur / fn).unlink()
            if cur != dst_dir and not any(cur.iterdir()):
                cur.rmdir()
    dst_dir.mkdir(parents=True, exist_ok=True)
    for dirpath, dirnames, filenames in os.walk(src_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in _EXCLUDED_COPY)
        rel_d = Path(dirpath).relative_to(src_dir)
        for fn in sorted(filenames):
            if fn.endswith(".pyc"):
                continue
            s_file = Path(dirpath) / fn
            d_file = dst_dir / rel_d / fn
            d_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s_file, d_file)


def _merge_claude_settings(settings_path: Path, package_name: str, installed_dir: Path, package_manifest: Mapping[str, object]) -> None:
    doc: dict[str, object] = {}
    if settings_path.is_file():
        try:
            loaded: object = json.loads(settings_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                doc = {str(k): v for k, v in loaded.items()}
        except (OSError, json.JSONDecodeError):
            doc = {}

    # Preserve existing hooks and tag package-owned entries with _apm_package
    raw_hooks = doc.get("hooks")
    hooks_map: dict[str, object] = {str(k): v for k, v in raw_hooks.items()} if isinstance(raw_hooks, dict) else {}
    session_script = installed_dir / "hooks" / "session-start.py"
    if session_script.is_file():
        cur = hooks_map.get("SessionStart")
        items = [x for x in (cur if isinstance(cur, list) else []) if not (isinstance(x, dict) and x.get("_apm_package") == package_name)]
        items.append({"type": "command", "command": f'python "{session_script}"', "_apm_package": package_name})
        hooks_map["SessionStart"] = items
    if hooks_map:
        doc["hooks"] = hooks_map

    # Merge optional MCP servers declared in plugin.json without touching user mcpServers
    raw_mcp = package_manifest.get("mcpServers")
    if isinstance(raw_mcp, dict) and raw_mcp:
        cur_mcp = doc.get("mcpServers")
        mcp_map: dict[str, object] = {str(k): v for k, v in cur_mcp.items()} if isinstance(cur_mcp, dict) else {}
        for srv_name, srv_cfg in raw_mcp.items():
            if isinstance(srv_cfg, dict):
                tagged = {**{str(k): v for k, v in srv_cfg.items()}, "_apm_package": package_name}
                mcp_map[f"{package_name}:{srv_name}"] = tagged
        doc["mcpServers"] = mcp_map

    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


def _prune_claude_settings(settings_path: Path, package_name: str) -> None:
    if not settings_path.is_file():
        return
    try:
        loaded: object = json.loads(settings_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    if not isinstance(loaded, dict):
        return
    doc: dict[str, object] = {str(k): v for k, v in loaded.items()}
    raw_hooks = doc.get("hooks")
    if isinstance(raw_hooks, dict):
        new_hooks: dict[str, object] = {}
        for ev, arr in raw_hooks.items():
            if isinstance(arr, list):
                kept = [x for x in arr if not (isinstance(x, dict) and x.get("_apm_package") == package_name)]
                if kept:
                    new_hooks[str(ev)] = kept
            else:
                new_hooks[str(ev)] = arr
        doc["hooks"] = new_hooks
    raw_mcp = doc.get("mcpServers")
    if isinstance(raw_mcp, dict):
        doc["mcpServers"] = {
            str(k): v
            for k, v in raw_mcp.items()
            if not (str(k).startswith(f"{package_name}:") or (isinstance(v, dict) and v.get("_apm_package") == package_name))
        }
    settings_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


def _merge_codex_toml(toml_path: Path, package_name: str, installed_dir: Path) -> None:
    existing = toml_path.read_text(encoding="utf-8") if toml_path.is_file() else ""
    begin_tag = f"# apm:begin {package_name}"
    end_tag = f"# apm:end {package_name}"
    pattern = re.compile(rf"\n?{re.escape(begin_tag)}.*?{re.escape(end_tag)}\n?", re.S)
    cleaned = pattern.sub("\n", existing).rstrip()
    block = (
        f"\n\n{begin_tag}\n"
        f"[plugins.\"{package_name}\"]\n"
        f"enabled = true\n"
        f"path = \"{installed_dir.as_posix()}\"\n"
        f"{end_tag}\n"
    )
    toml_path.parent.mkdir(parents=True, exist_ok=True)
    toml_path.write_text((cleaned + block).lstrip("\n"), encoding="utf-8")


def _prune_codex_toml(toml_path: Path, package_name: str) -> None:
    if not toml_path.is_file():
        return
    existing = toml_path.read_text(encoding="utf-8")
    begin_tag = f"# apm:begin {package_name}"
    end_tag = f"# apm:end {package_name}"
    pattern = re.compile(rf"\n?{re.escape(begin_tag)}.*?{re.escape(end_tag)}\n?", re.S)
    cleaned = pattern.sub("\n", existing).strip() + "\n"
    toml_path.write_text(cleaned, encoding="utf-8")


def preview_host_merge(
    *,
    package_dir: Path,
    package_name: str,
    scope_root: Path,
    hosts: Sequence[str],
    is_project_scope: bool = False,
) -> list[str]:
    """Build dry-run unified diff summary lines for merging package_name across hosts."""
    manifest = _read_package_manifest(package_dir)
    ver = str(manifest.get("version", "0.1.0"))
    lines: list[str] = []
    for host in hosts:
        dst = host_plugin_dir(scope_root, host, package_name, is_project_scope=is_project_scope)
        lines.append(f"Host [{host}] -> {dst}")
        lines.append(f"+ Install {package_name}@{ver} skills/rules/hooks")
        if host == "claude-code":
            lines.append(f"+ Merge attributed hook entries in {scope_root / '.claude' / 'settings.json'}")
        elif host == "codex":
            lines.append(f"+ Merge attributed # apm:begin {package_name} block in {scope_root / '.codex' / 'config.toml'}")
    lines.append("0 existing user-authored hooks or MCP entries removed.")
    return lines


def apply_host_merge(
    *,
    package_dir: Path,
    package_name: str,
    user_home: Path,
    scope_root: Path,
    hosts: Sequence[str],
    is_project_scope: bool = False,
    op_id: str | None = None,
) -> dict[str, object]:
    """Project package_dir into target hosts non-destructively after saving rollback backups."""
    run_id = op_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = user_home.resolve() / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "apm" / run_id
    backup_dir.mkdir(parents=True, exist_ok=True)
    manifest = _read_package_manifest(package_dir)
    ver = str(manifest.get("version", "0.1.0"))
    desc = str(manifest.get("description", ""))

    backup_manifest: dict[str, str] = {}
    host_digests: dict[str, str] = {}

    for host in hosts:
        dst = host_plugin_dir(scope_root, host, package_name, is_project_scope=is_project_scope)
        if dst.exists():
            shutil.copytree(dst, backup_dir / f"tree-{host}", dirs_exist_ok=True)
        _copy_clean_package_tree(package_dir, dst)
        _deduplicate_shared_baseline(dst)

        if host == "antigravity":
            for agy_unused in ("AGENTS.md", "GEMINI.md", "CLAUDE.md", "hooks/hooks.json"):
                unused_file = dst / agy_unused
                if unused_file.is_file():
                    unused_file.unlink()
        elif host == "claude-code":
            c_dir = dst / ".claude-plugin"
            c_dir.mkdir(exist_ok=True)
            (c_dir / "plugin.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            s_path = scope_root / ".claude" / "settings.json"
            if s_path.is_file():
                bak = backup_dir / "claude-settings.json"
                shutil.copy2(s_path, bak)
                backup_manifest[str(s_path)] = str(bak)
            _merge_claude_settings(s_path, package_name, dst, manifest)
        elif host == "codex":
            cx_dir = dst / ".codex-plugin"
            cx_dir.mkdir(exist_ok=True)
            (cx_dir / "plugin.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            t_path = scope_root / ".codex" / "config.toml"
            if t_path.is_file():
                bak = backup_dir / "codex-config.toml"
                shutil.copy2(t_path, bak)
                backup_manifest[str(t_path)] = str(bak)
            _merge_codex_toml(t_path, package_name, dst)
        elif host == "cursor":
            cu_dir = dst / ".cursor-plugin"
            cu_dir.mkdir(exist_ok=True)
            (cu_dir / "plugin.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        elif host == "hermes":
            (dst / "plugin.yaml").write_text(
                f'name: "{package_name}"\nversion: "{ver}"\ndescription: "{desc}"\n',
                encoding="utf-8",
            )
            if not (dst / "__init__.py").is_file():
                (dst / "__init__.py").write_text('"""Hermes package shim."""\n', encoding="utf-8")

        host_digests[host] = compute_tree_sha256(dst)

    (backup_dir / "restore-map.json").write_text(json.dumps(backup_manifest, indent=2) + "\n", encoding="utf-8")
    return {
        "op_id": run_id,
        "backup_dir": str(backup_dir),
        "host_digests": host_digests,
    }


def remove_host_package(
    *,
    package_name: str,
    scope_root: Path,
    hosts: Sequence[str],
    is_project_scope: bool = False,
) -> None:
    """Prune package-owned directories and attributed host settings while keeping user settings."""
    for host in hosts:
        dst = host_plugin_dir(scope_root, host, package_name, is_project_scope=is_project_scope)
        if dst.is_dir():
            for dirpath, _, filenames in os.walk(dst, topdown=False):
                cur = Path(dirpath)
                for fn in filenames:
                    (cur / fn).unlink()
                cur.rmdir()
        if host == "claude-code":
            _prune_claude_settings(scope_root / ".claude" / "settings.json", package_name)
        elif host == "codex":
            _prune_codex_toml(scope_root / ".codex" / "config.toml", package_name)


def rollback_host_merge(*, user_home: Path, op_id: str) -> dict[str, object]:
    """Restore backed-up host configuration files from an APM operation ID."""
    backup_dir = user_home.resolve() / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "apm" / op_id
    map_file = backup_dir / "restore-map.json"
    if not map_file.is_file():
        return {"passed": False, "error": f"Backup '{op_id}' not found."}
    loaded: object = json.loads(map_file.read_text(encoding="utf-8"))
    restored: list[str] = []
    if isinstance(loaded, dict):
        for orig_str, bak_str in loaded.items():
            bak = Path(str(bak_str))
            orig = Path(str(orig_str))
            if bak.is_file():
                orig.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(bak, orig)
                restored.append(str(orig))
    return {"passed": True, "op_id": op_id, "restored_files": restored}
