"""Responsibility: Discover installed plugin lifecycle hooks and detect official coding-host telemetry integrations.
Public interface:
+-- HOOK_TARGET_HOSTS
+-- HookDescriptor
+-- detect_official_telemetry_hosts(user_home)
`-- discover_plugin_hooks(user_home, repo_root)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import json
from pathlib import Path
import re

from package_manager.host_inventory import discover_external_installed_packages, resolve_installed_host_plugin_dir
from package_manager.host_merger import host_plugin_dir
from package_manager.lockfile import load_lockfile
from package_manager.skill_toggles import canonical_store_dir, snapshot_package_to_store

HOOK_TARGET_HOSTS: tuple[str, ...] = ("antigravity", "claude-code", "codex", "copilot", "cursor", "hermes")
_SCRIPT_SLUG_MAP: dict[str, tuple[str, str]] = {
    "safety_guard_hook.mjs": ("safety-guard", "Block destructive shell commands and frozen-directory writes before tool execution."),
    "skill_contract_hook.mjs": ("skill-contract", "Verify turn output contracts when a coding-harness turn stops."),
    "session-start.py": ("session-start", "Load three-scope path boundaries and file-management foundation at session start."),
    "otel-turn-exporter.py": ("telemetry-exporter", "Export secret-redacted OTLP turn spans to configured Langfuse, PostHog, and OTLP sinks."),
}
_SCRIPT_TOKEN_RE = re.compile(r"([A-Za-z0-9_-]+\.(?:py|mjs|js|sh))")


@dataclass(frozen=True)
class HookDescriptor:
    """Canonical lifecycle hook belonging to an installed plugin package."""

    hook_id: str
    plugin: str
    version: str
    slug: str
    events: tuple[str, ...]
    command: str
    agy_command: str
    matcher: str
    timeout: int
    summary: str
    is_telemetry: bool = False


def detect_official_telemetry_hosts(user_home: Path) -> dict[str, str]:
    """Detect coding hosts with active official telemetry integrations to prevent duplicate trace exports."""
    home = user_home.resolve()
    conflicts: dict[str, str] = {}
    claude_settings = home / ".claude" / "settings.json"
    if claude_settings.is_file() and "langfuse-observability" in claude_settings.read_text(encoding="utf-8", errors="ignore"):
        conflicts["claude-code"] = "Official Claude langfuse-observability integration active"
    claude_plugins = home / ".claude" / "plugins"
    if "claude-code" not in conflicts and claude_plugins.is_dir():
        for p in claude_plugins.rglob("plugin.json"):
            if "langfuse-observability" in p.read_text(encoding="utf-8", errors="ignore"):
                conflicts["claude-code"] = "Official Claude langfuse-observability plugin installed"
                break
    codex_toml = home / ".codex" / "config.toml"
    if codex_toml.is_file():
        raw = codex_toml.read_text(encoding="utf-8", errors="ignore")
        stripped = re.sub(r"# nyssa-telemetry:begin.*?# nyssa-telemetry:end", "", raw, flags=re.S)
        if re.search(r"(?m)^\[otel(?:\.|\])", stripped):
            conflicts["codex"] = "Native Codex [otel] exporter table active"
    return conflicts


def _infer_slug_and_summary(command: str, event_name: str, index: int) -> tuple[str, str, bool]:
    for script_name, (slug, desc) in _SCRIPT_SLUG_MAP.items():
        if script_name in command:
            return slug, desc, (script_name == "otel-turn-exporter.py")
    m = _SCRIPT_TOKEN_RE.search(command)
    if m:
        stem = Path(m.group(1)).stem.lower().replace("_", "-")
        return stem, f"Run {m.group(1)} during {event_name}.", ("otel" in stem or "telemetry" in stem)
    return f"{event_name.lower()}-{index}", f"Run {event_name} lifecycle command hook.", False


def _iter_manifest_commands(events_obj: Mapping[str, object]) -> list[tuple[str, str, str, int]]:
    rows: list[tuple[str, str, str, int]] = []
    for event_name, raw_entries in events_obj.items():
        if not isinstance(raw_entries, list):
            continue
        for item in raw_entries:
            if not isinstance(item, Mapping):
                continue
            matcher = str(item.get("matcher") or "")
            nested = item.get("hooks")
            if isinstance(nested, list):
                for sub in nested:
                    if isinstance(sub, Mapping) and isinstance(sub.get("command"), str):
                        t_out = int(sub["timeout"]) if isinstance(sub.get("timeout"), int) else 15
                        rows.append((str(event_name), str(sub["command"]), matcher, t_out))
            elif isinstance(item.get("command"), str):
                t_out = int(item["timeout"]) if isinstance(item.get("timeout"), int) else 15
                rows.append((str(event_name), str(item["command"]), matcher, t_out))
    return rows


def _read_pkg_version(pkg_dir: Path, fallback: str = "0.1.0") -> str:
    p_json = pkg_dir / "plugin.json"
    if p_json.is_file():
        try:
            doc: object = json.loads(p_json.read_text(encoding="utf-8"))
            if isinstance(doc, dict) and isinstance(doc.get("version"), str):
                return str(doc["version"])
        except (OSError, json.JSONDecodeError):
            pass
    return fallback


def _discover_installed_plugin_roots(user_home: Path, repo_root: Path | None) -> dict[str, tuple[str, Path, tuple[str, ...]]]:
    home = user_home.resolve()
    locks = load_lockfile(home)
    discovered: dict[str, tuple[str, Path, tuple[str, ...]]] = {}
    for pkg_name, entry in locks.items():
        s_dir = canonical_store_dir(home, pkg_name, entry.version)
        if not s_dir.is_dir():
            for h in entry.hosts:
                hd = host_plugin_dir(home, h, pkg_name)
                if hd.is_dir():
                    s_dir = snapshot_package_to_store(hd, scope_root=home, package_name=pkg_name, version=entry.version)
                    break
        if s_dir.is_dir():
            discovered[pkg_name] = (entry.version, s_dir, tuple(h for h in entry.hosts if h in HOOK_TARGET_HOSTS))

    for ext in discover_external_installed_packages(home):
        pkg_name = str(ext.get("name") or "").strip()
        if not pkg_name or pkg_name in discovered:
            continue
        ver = str(ext.get("version") or "0.1.0")
        s_dir = canonical_store_dir(home, pkg_name, ver)
        present_hosts = tuple(h for h in HOOK_TARGET_HOSTS if resolve_installed_host_plugin_dir(home, h, pkg_name) is not None)
        if not s_dir.is_dir():
            for h in ("copilot", *present_hosts):
                hd = resolve_installed_host_plugin_dir(home, h, pkg_name)
                if hd is not None and ((hd / "hooks.json").is_file() or (hd / "hooks" / "hooks.json").is_file() or (hd / "plugin.json").is_file()):
                    s_dir = snapshot_package_to_store(hd, scope_root=home, package_name=pkg_name, version=ver)
                    break
        if s_dir.is_dir() and present_hosts:
            discovered[pkg_name] = (ver, s_dir, present_hosts)

    for host in HOOK_TARGET_HOSTS:
        parent_dir = host_plugin_dir(home, host, "__probe__").parent
        if not parent_dir.is_dir():
            continue
        for child in sorted(parent_dir.iterdir()):
            if not child.is_dir() or child.name in discovered:
                continue
            if not ((child / "hooks.json").is_file() or (child / "hooks" / "hooks.json").is_file() or (child / "plugin.json").is_file()):
                continue
            ver = _read_pkg_version(child)
            s_dir = canonical_store_dir(home, child.name, ver)
            if not s_dir.is_dir():
                s_dir = snapshot_package_to_store(child, scope_root=home, package_name=child.name, version=ver)
            present_hosts = tuple(h for h in HOOK_TARGET_HOSTS if resolve_installed_host_plugin_dir(home, h, child.name) is not None)
            discovered[child.name] = (ver, s_dir, present_hosts or (host,))

    if "agent-skills" not in discovered:
        bundle_root = repo_root if (repo_root is not None and (repo_root / "hooks" / "session-start.py").is_file()) else Path(__file__).resolve().parents[2]
        ver = _read_pkg_version(bundle_root)
        present = tuple(h for h in HOOK_TARGET_HOSTS if resolve_installed_host_plugin_dir(home, h, "agent-skills") is not None) or ("antigravity", "claude-code", "codex", "cursor")
        discovered["agent-skills"] = (ver, bundle_root, present)
    return discovered


def discover_plugin_hooks(user_home: Path, repo_root: Path | None = None) -> tuple[dict[str, tuple[str, tuple[str, ...]]], tuple[HookDescriptor, ...]]:
    """Discover all lifecycle hooks across installed plugins, returning (plugin_meta, descriptors)."""
    roots = _discover_installed_plugin_roots(user_home, repo_root)
    plugin_meta: dict[str, tuple[str, tuple[str, ...]]] = {}
    descriptors: list[HookDescriptor] = []

    for pkg_name in ["agent-skills", *sorted(k for k in roots if k != "agent-skills")]:
        ver, p_dir, p_hosts = roots[pkg_name]
        plugin_meta[pkg_name] = (ver, p_hosts)
        portable_map: dict[str, tuple[list[str], str, str, int, str, bool]] = {}
        agy_cmds: dict[str, str] = {}

        agy_file = p_dir / "hooks.json"
        if agy_file.is_file():
            try:
                agy_doc: object = json.loads(agy_file.read_text(encoding="utf-8"))
                if isinstance(agy_doc, dict):
                    for sec_val in agy_doc.values():
                        if isinstance(sec_val, Mapping):
                            for idx, (ev, cmd, matcher, t_out) in enumerate(_iter_manifest_commands(sec_val), start=1):
                                slug, summary, is_tel = _infer_slug_and_summary(cmd, ev, idx)
                                agy_cmds[slug] = cmd
                                entry = portable_map.setdefault(slug, ([], cmd, matcher, t_out, summary, is_tel))
                                if ev not in entry[0]:
                                    entry[0].append(ev)
            except (OSError, json.JSONDecodeError):
                pass

        port_file = p_dir / "hooks" / "hooks.json"
        if port_file.is_file():
            try:
                port_doc: object = json.loads(port_file.read_text(encoding="utf-8"))
                if isinstance(port_doc, dict) and isinstance(port_doc.get("hooks"), Mapping):
                    for idx, (ev, cmd, matcher, t_out) in enumerate(_iter_manifest_commands(port_doc["hooks"]), start=1):
                        slug, summary, is_tel = _infer_slug_and_summary(cmd, ev, idx)
                        if slug in portable_map:
                            evs, _, old_m, old_t, old_s, old_tel = portable_map[slug]
                            if ev not in evs:
                                evs.append(ev)
                            portable_map[slug] = (evs, cmd, matcher or old_m, t_out or old_t, summary or old_s, is_tel or old_tel)
                        else:
                            portable_map[slug] = ([ev], cmd, matcher, t_out, summary, is_tel)
            except (OSError, json.JSONDecodeError):
                pass

        if pkg_name == "agent-skills" and "telemetry-exporter" not in portable_map and (p_dir / "hooks" / "otel-turn-exporter.py").is_file():
            _, desc = _SCRIPT_SLUG_MAP["otel-turn-exporter.py"]
            portable_map["telemetry-exporter"] = (["Stop", "SessionEnd"], 'python "${CLAUDE_PLUGIN_ROOT}/hooks/otel-turn-exporter.py"', "", 15, desc, True)

        for slug, (evs, port_cmd, matcher, t_out, summary, is_tel) in portable_map.items():
            default_agy = 'python "./hooks/otel-turn-exporter.py"' if slug == "telemetry-exporter" else port_cmd.replace("${CLAUDE_PLUGIN_ROOT}", ".")
            descriptors.append(
                HookDescriptor(
                    hook_id=f"{pkg_name}:{slug}",
                    plugin=pkg_name,
                    version=ver,
                    slug=slug,
                    events=tuple(evs),
                    command=port_cmd,
                    agy_command=agy_cmds.get(slug, default_agy),
                    matcher=matcher,
                    timeout=t_out,
                    summary=summary,
                    is_telemetry=is_tel,
                )
            )
    return plugin_meta, tuple(descriptors)
