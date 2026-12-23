"""Responsibility: Preview, project, and roll back per-plugin lifecycle hooks non-destructively across coding hosts with lockfile parity.
Public interface:
+-- apply_hook_projections()
+-- preview_hook_projections()
+-- rollback_hook_projections()
`-- run_hooks_cli(args)
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
import difflib
import json
from pathlib import Path
import re
import shutil

from package_manager.hook_discovery import HOOK_TARGET_HOSTS, HookDescriptor, discover_plugin_hooks
from package_manager.hook_toggles import build_hooks_viewmodel, set_hook_toggle
from package_manager.host_inventory import resolve_installed_host_plugin_dir
from package_manager.host_merger import host_plugin_dir
from package_manager.lockfile import PackageLockEntry, compute_tree_sha256, load_lockfile, save_lockfile
from package_manager.package_search import render_hooks_list_markdown
from package_manager.skill_toggles import canonical_store_dir, snapshot_package_to_store

_CODEX_HOOKS_BEGIN = "# apm-hooks:begin"
_CODEX_HOOKS_END = "# apm-hooks:end"


def _resolve_host_command(desc: HookDescriptor, user_home: Path, host: str, repo_root: Path | None) -> str:
    plugin_dir = host_plugin_dir(user_home, host, desc.plugin)
    if not plugin_dir.is_dir() and desc.plugin == "agent-skills":
        plugin_dir = repo_root if (repo_root is not None and (repo_root / "hooks").is_dir()) else Path(__file__).resolve().parents[2]
    p_posix = plugin_dir.resolve().as_posix()
    if host == "antigravity":
        return desc.agy_command
    cmd = desc.command.replace("${CLAUDE_PLUGIN_ROOT}", p_posix).replace("${PLUGIN_ROOT}", p_posix)
    if desc.slug == "telemetry-exporter" and "${" not in desc.command and "./hooks/" in cmd:
        return f'python "{p_posix}/hooks/otel-turn-exporter.py"'
    return cmd


def _active_descriptors_by_host(user_home: Path, repo_root: Path | None, target_hosts: Sequence[str], plugin_filter: str | None) -> tuple[dict[str, list[HookDescriptor]], set[str]]:
    vm = build_hooks_viewmodel(user_home=user_home, repo_root=repo_root)
    _, descriptors = discover_plugin_hooks(user_home, repo_root=repo_root)
    by_id = {d.hook_id: d for d in descriptors}
    active_by_host: dict[str, list[HookDescriptor]] = {h: [] for h in target_hosts if h in HOOK_TARGET_HOSTS}
    managed_plugins: set[str] = set()
    raw_plugins = vm.get("plugins")
    if isinstance(raw_plugins, list):
        for p_card in raw_plugins:
            if not isinstance(p_card, Mapping):
                continue
            p_name = str(p_card.get("plugin") or "")
            if plugin_filter and p_name != plugin_filter:
                continue
            managed_plugins.add(p_name)
            raw_hlist = p_card.get("hooks")
            h_list = raw_hlist if isinstance(raw_hlist, list) else []
            for h_row in h_list:
                if not isinstance(h_row, Mapping) or not h_row.get("effective_enabled"):
                    continue
                desc = by_id.get(str(h_row.get("hook_id") or ""))
                h_hosts = h_row.get("hosts")
                if desc is not None and isinstance(h_hosts, list):
                    for host in h_hosts:
                        if str(host) in active_by_host:
                            active_by_host[str(host)].append(desc)
    return active_by_host, managed_plugins


def _build_antigravity_plugin_hooks_json(plugin_name: str, hooks: Sequence[HookDescriptor]) -> str:
    events_map: dict[str, list[dict[str, object]]] = {}
    tel_stop: list[dict[str, object]] = []
    for desc in hooks:
        for ev in desc.events:
            if ev == "SessionEnd":
                continue
            cmd_obj: dict[str, object] = {"type": "command", "command": desc.agy_command, "timeout": desc.timeout}
            if desc.is_telemetry:
                tel_stop.append(cmd_obj)
            elif desc.matcher:
                events_map.setdefault(ev, []).append({"matcher": desc.matcher, "hooks": [cmd_obj]})
            else:
                events_map.setdefault(ev, []).append(cmd_obj)
    doc: dict[str, object] = {}
    if events_map:
        doc[plugin_name] = events_map
    if tel_stop:
        doc["agent-skills-telemetry"] = {"Stop": tel_stop}
    return json.dumps(doc, indent=2) + "\n"


def _is_managed_entry(entry: object, managed_plugins: set[str], manage_telemetry: bool) -> bool:
    if not isinstance(entry, Mapping):
        return False
    pkg = entry.get("_apm_package")
    hid = entry.get("_apm_hook_id")
    if (isinstance(pkg, str) and pkg in managed_plugins) or (isinstance(hid, str) and hid.split(":", 1)[0] in managed_plugins):
        return True
    if manage_telemetry and bool(entry.get("_nyssa_telemetry")):
        return True
    nested = entry.get("hooks")
    return bool(isinstance(nested, list) and nested and all(_is_managed_entry(sub, managed_plugins, manage_telemetry) for sub in nested))


def _build_merged_json_hooks(existing_text: str, hooks: Sequence[HookDescriptor], managed_plugins: set[str], *, user_home: Path, host: str, repo_root: Path | None) -> str:
    doc: dict[str, object] = {}
    if existing_text.strip():
        try:
            loaded: object = json.loads(existing_text)
            if isinstance(loaded, dict):
                doc = {str(k): v for k, v in loaded.items()}
        except json.JSONDecodeError:
            doc = {}
    raw_hooks = doc.get("hooks")
    hooks_map: dict[str, list[object]] = {}
    manage_tel = "agent-skills" in managed_plugins
    if isinstance(raw_hooks, dict):
        for ev, arr in raw_hooks.items():
            if isinstance(arr, list):
                kept = [x for x in arr if not _is_managed_entry(x, managed_plugins, manage_tel)]
                if kept:
                    hooks_map[str(ev)] = kept
    for desc in hooks:
        cmd = _resolve_host_command(desc, user_home, host, repo_root)
        base_entry: dict[str, object] = {"type": "command", "command": cmd, "timeout": desc.timeout, "_apm_package": desc.plugin, "_apm_hook_id": desc.hook_id}
        if desc.is_telemetry:
            base_entry["_nyssa_telemetry"] = True
        for ev in desc.events:
            wrapped: object = {"matcher": desc.matcher, "hooks": [base_entry], "_apm_package": desc.plugin, "_apm_hook_id": desc.hook_id} if desc.matcher else base_entry
            hooks_map.setdefault(ev, []).append(wrapped)
    doc["hooks"] = hooks_map
    return json.dumps(doc, indent=2) + "\n"


def _build_portable_plugin_hooks_json(hooks: Sequence[HookDescriptor]) -> str:
    events_map: dict[str, list[dict[str, object]]] = {}
    for desc in hooks:
        cmd_obj: dict[str, object] = {"type": "command", "command": desc.command, "timeout": desc.timeout}
        for ev in desc.events:
            entry: dict[str, object] = {"matcher": desc.matcher, "hooks": [cmd_obj]} if desc.matcher else {"hooks": [cmd_obj]}
            events_map.setdefault(ev, []).append(entry)
    return json.dumps({"hooks": events_map}, indent=2) + "\n"


def _prune_legacy_claude_hooks_json(existing_text: str, managed_plugins: set[str]) -> str:
    if not existing_text.strip():
        return existing_text
    try:
        loaded: object = json.loads(existing_text)
    except json.JSONDecodeError:
        return existing_text
    if not isinstance(loaded, dict) or not isinstance(loaded.get("hooks"), dict):
        return existing_text
    manage_tel = "agent-skills" in managed_plugins
    new_hooks: dict[str, object] = {}
    changed = False
    for ev, arr in loaded["hooks"].items():
        if isinstance(arr, list):
            kept = [x for x in arr if not _is_managed_entry(x, managed_plugins, manage_tel)]
            changed = changed or (len(kept) != len(arr))
            if kept:
                new_hooks[str(ev)] = kept
        else:
            new_hooks[str(ev)] = arr
    if not changed:
        return existing_text
    doc = {str(k): v for k, v in loaded.items()}
    doc["hooks"] = new_hooks if new_hooks else doc.pop("hooks", None)
    if not new_hooks:
        doc.pop("hooks", None)
    return json.dumps(doc, indent=2) + "\n"


def _strip_legacy_codex_apm_hooks_toml(existing_text: str) -> str:
    if _CODEX_HOOKS_BEGIN not in existing_text:
        return existing_text
    cleaned = re.sub(rf"\n?{re.escape(_CODEX_HOOKS_BEGIN)}.*?{re.escape(_CODEX_HOOKS_END)}\n?", "\n", existing_text, flags=re.S).rstrip()
    return (cleaned + "\n") if cleaned else ""


def _compute_planned_writes(*, user_home: Path, repo_root: Path | None, hosts: Sequence[str], plugin: str | None) -> list[tuple[str, Path, str]]:
    home = user_home.resolve()
    active_by_host, managed_plugins = _active_descriptors_by_host(home, repo_root, hosts, plugin)
    plugin_meta, all_descs = discover_plugin_hooks(home, repo_root=repo_root)
    plugins_with_hooks = {d.plugin for d in all_descs}
    writes: list[tuple[str, Path, str]] = []
    for host in hosts:
        if host not in active_by_host:
            continue
        h_hooks = active_by_host[host]
        if host == "antigravity":
            for pkg in sorted(managed_plugins & plugins_with_hooks):
                p_dir = resolve_installed_host_plugin_dir(home, "antigravity", pkg) or host_plugin_dir(home, "antigravity", pkg)
                if p_dir.is_dir():
                    writes.append((f"antigravity:{pkg}", p_dir / "hooks.json", _build_antigravity_plugin_hooks_json(pkg, [d for d in h_hooks if d.plugin == pkg])))
        elif host in {"claude-code", "codex", "copilot"}:
            for pkg in sorted(managed_plugins & plugins_with_hooks):
                p_dir = resolve_installed_host_plugin_dir(home, host, pkg)
                if p_dir is None:
                    cand = host_plugin_dir(home, host, pkg)
                    p_dir = cand if cand.is_dir() else None
                if p_dir is not None and p_dir.is_dir():
                    ver = plugin_meta.get(pkg, ("0.1.0", ()))[0]
                    if not canonical_store_dir(home, pkg, ver).is_dir():
                        snapshot_package_to_store(p_dir, scope_root=home, package_name=pkg, version=ver)
                    writes.append((f"{host}:{pkg}", p_dir / "hooks" / "hooks.json", _build_portable_plugin_hooks_json([d for d in h_hooks if d.plugin == pkg])))
            if host == "claude-code":
                target = home / ".claude" / "settings.json"
                if target.is_file():
                    writes.append(("claude-code:settings", target, _prune_legacy_claude_hooks_json(target.read_text(encoding="utf-8"), managed_plugins)))
            elif host == "codex":
                target = home / ".codex" / "config.toml"
                if target.is_file():
                    old = target.read_text(encoding="utf-8")
                    cleaned = _strip_legacy_codex_apm_hooks_toml(old)
                    if cleaned != old:
                        writes.append(("codex:config", target, cleaned))
        elif host == "cursor":
            target = home / ".cursor" / "hooks.json"
            old = target.read_text(encoding="utf-8") if target.is_file() else ""
            writes.append((host, target, _build_merged_json_hooks(old, h_hooks, managed_plugins, user_home=home, host=host, repo_root=repo_root)))
        elif host == "hermes":
            for pkg in sorted(managed_plugins & plugins_with_hooks):
                p_dir = host_plugin_dir(home, "hermes", pkg)
                if p_dir.is_dir():
                    pkg_hooks = [{"hook_id": d.hook_id, "events": list(d.events), "command": _resolve_host_command(d, home, "hermes", repo_root)} for d in h_hooks if d.plugin == pkg]
                    writes.append((f"hermes:{pkg}", p_dir / "hooks-bridge.json", json.dumps({"plugin": pkg, "hooks": pkg_hooks}, indent=2) + "\n"))
    return writes


def _refresh_all_lock_digests(user_home: Path) -> None:
    locks = load_lockfile(user_home)
    if not locks:
        return
    changed = False
    for pkg_name, cur in list(locks.items()):
        updated = dict(cur.host_digests)
        for host in cur.hosts:
            dst = host_plugin_dir(user_home, host, pkg_name, is_project_scope=False)
            if dst.is_dir():
                sha = compute_tree_sha256(dst)
                if updated.get(host) != sha:
                    updated[host] = sha
                    changed = True
        locks[pkg_name] = PackageLockEntry(cur.name, cur.version, cur.source, cur.sha256, cur.pinned, cur.hosts, cur.installed_at, updated)
    if changed:
        save_lockfile(user_home, locks)


def preview_hook_projections(*, user_home: Path, repo_root: Path | None = None, hosts: Sequence[str] = HOOK_TARGET_HOSTS, plugin: str | None = None) -> dict[str, object]:
    """Generate dry-run unified diffs for per-plugin hook projections without modifying disk."""
    writes = _compute_planned_writes(user_home=user_home, repo_root=repo_root, hosts=hosts, plugin=plugin)
    diffs: dict[str, str] = {}
    diff_lines: list[str] = []
    for label, target, new_text in writes:
        old_text = target.read_text(encoding="utf-8") if target.is_file() else ""
        udiff = "".join(difflib.unified_diff(old_text.splitlines(keepends=True), new_text.splitlines(keepends=True), fromfile=f"a/{label}/{target.name}", tofile=f"b/{label}/{target.name}"))
        diffs[label] = udiff or "(already up to date)"
        if udiff:
            diff_lines.extend(ln.rstrip("\r\n") for ln in udiff.splitlines())
    if not diff_lines:
        diff_lines.append("(all target host hook manifests already match configured toggles)")
    return {"passed": True, "targets": list(diffs.keys()), "diffs": diffs, "lines": diff_lines}


def apply_hook_projections(*, user_home: Path, repo_root: Path | None = None, hosts: Sequence[str] = HOOK_TARGET_HOSTS, plugin: str | None = None, op_id: str | None = None) -> dict[str, object]:
    """Save timestamped backups under Global runtime/backups/hooks/, write host hooks, and refresh lock.json digests."""
    home = user_home.resolve()
    run_id = op_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = home / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "hooks" / run_id
    backup_dir.mkdir(parents=True, exist_ok=True)
    writes = _compute_planned_writes(user_home=home, repo_root=repo_root, hosts=hosts, plugin=plugin)
    manifest_rows: list[dict[str, object]] = []
    updated_targets: list[str] = []
    for idx, (label, target, new_text) in enumerate(writes):
        existed = target.is_file()
        bak_path = backup_dir / f"{idx:02d}-{label.replace(':', '-')}-{target.name}"
        if existed:
            shutil.copy2(target, bak_path)
        manifest_rows.append({"label": label, "target": str(target), "existed": existed, "backup": str(bak_path) if existed else None})
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(new_text, encoding="utf-8")
        updated_targets.append(label)
    (backup_dir / "manifest.json").write_text(json.dumps(manifest_rows, indent=2) + "\n", encoding="utf-8")
    _refresh_all_lock_digests(home)
    return {"passed": True, "op_id": run_id, "backup_dir": str(backup_dir), "updated_targets": updated_targets}


def rollback_hook_projections(*, user_home: Path, op_id: str) -> dict[str, object]:
    """Restore exact pre-projection host hook manifests from runtime/backups/hooks/<op_id>/ and refresh lock.json."""
    home = user_home.resolve()
    manifest_file = home / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "hooks" / op_id / "manifest.json"
    if not manifest_file.is_file():
        return {"passed": False, "error": f"Hook backup '{op_id}' not found."}
    loaded: object = json.loads(manifest_file.read_text(encoding="utf-8"))
    restored: list[str] = []
    if isinstance(loaded, list):
        for row in loaded:
            if not isinstance(row, Mapping):
                continue
            target = Path(str(row.get("target") or ""))
            bak = row.get("backup")
            if bool(row.get("existed")) and isinstance(bak, str) and Path(bak).is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(Path(bak), target)
                restored.append(str(target))
            elif not bool(row.get("existed")) and target.is_file():
                target.unlink()
                restored.append(str(target))
    _refresh_all_lock_digests(home)
    return {"passed": True, "op_id": op_id, "restored": restored}


def run_hooks_cli(args: argparse.Namespace) -> int:
    """Execute apm.py hooks list|enable|disable|diff|apply|rollback subcommands with JSON output."""
    action = str(getattr(args, "action", "list") or "list")
    home = Path(args.user_home).resolve()
    repo = Path(args.repo_root).resolve() if getattr(args, "repo_root", None) else None
    plugin = getattr(args, "plugin", None)
    hook_id = getattr(args, "hook_id", None)
    hosts = tuple(args.hosts) if getattr(args, "hosts", None) else HOOK_TARGET_HOSTS
    scope = str(getattr(args, "scope", "global") or "global")
    if action == "list":
        vm = build_hooks_viewmodel(user_home=home, repo_root=repo)
        print(json.dumps(vm, indent=2) if getattr(args, "json", False) else render_hooks_list_markdown(vm))
        return 0
    if action in {"enable", "disable"}:
        tog = set_hook_toggle(user_home=home, repo_root=repo, plugin=plugin if not hook_id else None, hook_id=hook_id, enabled=(action == "enable"), hosts=list(args.hosts) if getattr(args, "hosts", None) else None, scope=scope)
        if not tog.get("passed"):
            print(json.dumps(tog, indent=2))
            return 1
        applied = apply_hook_projections(user_home=home, repo_root=repo, hosts=hosts, plugin=plugin)
        print(json.dumps({**tog, "projection": applied}, indent=2))
        return 0 if bool(applied.get("passed")) else 1
    if action == "diff":
        print(json.dumps(preview_hook_projections(user_home=home, repo_root=repo, hosts=hosts, plugin=plugin), indent=2))
        return 0
    if action == "apply":
        res = apply_hook_projections(user_home=home, repo_root=repo, hosts=hosts, plugin=plugin)
    else:
        op = str(getattr(args, "op_id", "") or "").strip()
        res = rollback_hook_projections(user_home=home, op_id=op) if op else {"passed": False, "error": "--op-id is required for hooks rollback."}
    print(json.dumps(res, indent=2))
    return 0 if bool(res.get("passed")) else 1
