"""Responsibility: Dispatch CSRF-protected /api/hooks/* JSON requests for the Local Web Console per-plugin Hooks tab.
Public interface:
`-- dispatch_hooks_post(path, payload)
"""

from __future__ import annotations

from pathlib import Path

from package_manager.hook_discovery import HOOK_TARGET_HOSTS
from package_manager.hook_projector import (
    apply_hook_projections,
    preview_hook_projections,
    rollback_hook_projections,
)
from package_manager.hook_toggles import set_hook_toggle


def _str_or_none(val: object) -> str | None:
    return str(val).strip() if isinstance(val, str) and str(val).strip() else None


def _hosts_or_default(val: object) -> list[str]:
    if isinstance(val, list):
        return [str(x) for x in val if str(x) in HOOK_TARGET_HOSTS]
    return list(HOOK_TARGET_HOSTS)


def dispatch_hooks_post(
    path: str,
    payload: dict[str, object],
    *,
    user_home: Path,
    repo_root: Path,
) -> tuple[int, dict[str, object]]:
    """Handle /api/hooks/toggle, /api/hooks/diff, /api/hooks/apply, and /api/hooks/rollback."""
    plugin = _str_or_none(payload.get("plugin"))
    hook_id = _str_or_none(payload.get("hook_id"))
    scope = str(payload.get("scope") or "global")

    if path == "/api/hooks/toggle":
        raw_enabled = payload.get("enabled")
        enabled_opt = bool(raw_enabled) if isinstance(raw_enabled, bool) else None
        raw_hosts = payload.get("hosts")
        hosts_opt = [str(x) for x in raw_hosts if str(x) in HOOK_TARGET_HOSTS] if isinstance(raw_hosts, list) else None
        tog = set_hook_toggle(
            user_home=user_home,
            repo_root=repo_root,
            plugin=plugin,
            hook_id=hook_id,
            enabled=enabled_opt,
            hosts=hosts_opt,
            scope=scope,
        )
        if not tog.get("passed"):
            return 400, tog
        proj = apply_hook_projections(user_home=user_home, repo_root=repo_root, plugin=plugin)
        return 200, {**tog, "projection": proj}

    if path == "/api/hooks/diff":
        hosts = _hosts_or_default(payload.get("hosts"))
        return 200, preview_hook_projections(user_home=user_home, repo_root=repo_root, hosts=hosts, plugin=plugin)

    if path == "/api/hooks/apply":
        hosts = _hosts_or_default(payload.get("hosts"))
        return 200, apply_hook_projections(user_home=user_home, repo_root=repo_root, hosts=hosts, plugin=plugin)

    if path == "/api/hooks/rollback":
        op_id = _str_or_none(payload.get("op_id"))
        if not op_id:
            return 400, {"passed": False, "error": "Missing 'op_id' for hook rollback."}
        res = rollback_hook_projections(user_home=user_home, op_id=op_id)
        return (200 if res.get("passed") else 404), res

    return 404, {"passed": False, "error": f"Unknown hooks API route '{path}'."}
