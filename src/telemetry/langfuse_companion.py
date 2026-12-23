"""Responsibility: Detect official Langfuse skill channels, delegate installation to npx skills add, and prune duplicate APM projections.
Public interface:
+-- LANGFUSE_COMPANION_SKILLS
+-- LANGFUSE_UPSTREAM_NPX_CMD
+-- inspect_langfuse_skill_channels()
+-- install_or_sync_langfuse_skills()
`-- prune_duplicate_langfuse_projections()
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess

from package_manager.host_merger import host_plugin_dir, remove_host_package
from package_manager.lockfile import PackageLockEntry, load_lockfile, save_lockfile
from package_manager.resolver import install_package
from telemetry.host_mcp import inspect_host_langfuse_mcp

LANGFUSE_COMPANION_SKILLS: tuple[str, ...] = ("langfuse", "migrate-to-langfuse")
LANGFUSE_UPSTREAM_APM_CMD = "apm install -g langfuse/skills --skill langfuse --skill migrate-to-langfuse"
LANGFUSE_UPSTREAM_NPX_CMD = "npx --yes skills add langfuse/skills -g --skill langfuse migrate-to-langfuse -y"
_AGENTS_SHARED_HOSTS: tuple[str, ...] = ("antigravity", "claude-code", "codex", "cursor")
_MCP_BUNDLED_SKILL_HOSTS: frozenset[str] = frozenset({"claude-code"})
NpxRunner = Callable[[list[str]], tuple[int, str, str]]


def _default_npx_runner(cmd: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90, check=False)  # noqa: S603
    return int(proc.returncode), proc.stdout, proc.stderr


def inspect_langfuse_skill_channels(
    *,
    user_home: Path,
    repo_root: Path | None = None,
) -> dict[str, object]:
    """Inspect ~/.agents/skills, project .agents/skills, MCP Bundled Skills, and APM projections for Langfuse skills."""
    home = user_home.resolve()
    global_agents_dir = home / ".agents" / "skills"
    global_lf = (global_agents_dir / "langfuse" / "SKILL.md").is_file()
    global_mig = (global_agents_dir / "migrate-to-langfuse" / "SKILL.md").is_file()

    project_lf = False
    project_mig = False
    if repo_root is not None:
        resolved_repo = repo_root.resolve()
        is_self_repo = (resolved_repo / "skills" / "agent-telemetry" / "SKILL.md").is_file()
        if not is_self_repo:
            proj_agents = resolved_repo / ".agents" / "skills"
            project_lf = (proj_agents / "langfuse" / "SKILL.md").is_file()
            project_mig = (proj_agents / "migrate-to-langfuse" / "SKILL.md").is_file()

    mcp_view = inspect_host_langfuse_mcp(user_home=home)
    mcp_rows = mcp_view.get("hosts")
    mcp_bundled_hosts: list[str] = []
    if isinstance(mcp_rows, list):
        for row in mcp_rows:
            if isinstance(row, dict) and bool(row.get("langfuse_mcp")):
                h_name = str(row.get("host") or "")
                if h_name in _MCP_BUNDLED_SKILL_HOSTS:
                    mcp_bundled_hosts.append(h_name)

    apm_hosts: list[str] = []
    apm_has_migrate = False
    for host in (*_AGENTS_SHARED_HOSTS, "openclaw", "hermes"):
        p_dir = host_plugin_dir(home, host, "langfuse", is_project_scope=False)
        if (p_dir / "skills" / "langfuse" / "SKILL.md").is_file():
            apm_hosts.append(host)
            if (p_dir / "skills" / "migrate-to-langfuse" / "SKILL.md").is_file():
                apm_has_migrate = True

    locks = load_lockfile(home)
    in_lock = "langfuse" in locks

    active_channels: list[str] = []
    if global_lf or project_lf:
        active_channels.append("npx-agents-skills")
    if mcp_bundled_hosts:
        active_channels.append("mcp-bundled-skills")
    if apm_hosts or in_lock:
        active_channels.append("apm-projection")

    duplicate_apm_hosts: list[str] = []
    for host in apm_hosts:
        covered_by_agents_dir = (global_lf or project_lf) and host in _AGENTS_SHARED_HOSTS
        covered_by_mcp_skills = host in mcp_bundled_hosts
        if covered_by_agents_dir or covered_by_mcp_skills:
            duplicate_apm_hosts.append(host)

    installed = bool(global_lf or project_lf or mcp_bundled_hosts or apm_hosts or in_lock)
    migrate_installed = bool(global_mig or project_mig or mcp_bundled_hosts or apm_has_migrate)
    primary_channel = active_channels[0] if active_channels else "none"
    return {
        "installed": installed,
        "migrate_skill_installed": migrate_installed,
        "package": "langfuse",
        "skills": list(LANGFUSE_COMPANION_SKILLS),
        "primary_channel": primary_channel,
        "active_channels": active_channels,
        "global_agents_skills": global_lf,
        "project_agents_skills": project_lf,
        "mcp_bundled_hosts": mcp_bundled_hosts,
        "apm_hosts": apm_hosts,
        "duplicate_apm_hosts": duplicate_apm_hosts,
        "has_duplicates": len(duplicate_apm_hosts) > 0,
        "source": "github:langfuse/skills",
        "npx_command": LANGFUSE_UPSTREAM_NPX_CMD,
    }


def prune_duplicate_langfuse_projections(
    *,
    user_home: Path,
    repo_root: Path | None = None,
    op_id: str | None = None,
) -> dict[str, object]:
    """Back up and remove redundant APM langfuse host projections when npx/.agents or MCP Bundled Skills is active."""
    home = user_home.resolve()
    state = inspect_langfuse_skill_channels(user_home=home, repo_root=repo_root)
    raw_dups = state.get("duplicate_apm_hosts")
    dup_hosts = [str(x) for x in raw_dups] if isinstance(raw_dups, list) else []
    if not dup_hosts:
        return {"passed": True, "pruned_hosts": [], "backup_dir": None, "remaining_apm_hosts": state.get("apm_hosts", [])}

    run_id = op_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    backup_dir = home / ".nyssa-ai" / "agent-skills" / "runtime" / "backups" / "langfuse-dedupe" / run_id
    backup_dir.mkdir(parents=True, exist_ok=True)

    for host in dup_hosts:
        p_dir = host_plugin_dir(home, host, "langfuse", is_project_scope=False)
        if p_dir.is_dir():
            shutil.copytree(p_dir, backup_dir / f"tree-{host}", dirs_exist_ok=True)

    remove_host_package(package_name="langfuse", scope_root=home, hosts=dup_hosts, is_project_scope=False)

    locks = load_lockfile(home)
    cur = locks.get("langfuse")
    remaining_hosts: list[str] = []
    if cur is not None:
        remaining_hosts = [h for h in cur.hosts if h not in dup_hosts]
        if remaining_hosts:
            kept_digests = {k: v for k, v in cur.host_digests.items() if k in remaining_hosts}
            locks["langfuse"] = PackageLockEntry(
                name=cur.name,
                version=cur.version,
                source=cur.source,
                sha256=cur.sha256,
                pinned=cur.pinned,
                hosts=tuple(remaining_hosts),
                installed_at=cur.installed_at,
                host_digests=kept_digests,
            )
        else:
            locks.pop("langfuse", None)
        save_lockfile(home, locks)

    (backup_dir / "manifest.json").write_text(
        json.dumps({"op_id": run_id, "pruned_hosts": dup_hosts, "remaining_apm_hosts": remaining_hosts}, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "passed": True,
        "op_id": run_id,
        "pruned_hosts": dup_hosts,
        "remaining_apm_hosts": remaining_hosts,
        "backup_dir": str(backup_dir),
    }


def install_or_sync_langfuse_skills(
    *,
    user_home: Path,
    repo_root: Path | None = None,
    hosts: Sequence[str] = ("antigravity", "claude-code", "codex", "cursor"),
    langfuse_skill_source: str = "github:langfuse/skills",
    apm_bin: str | None = None,
    apm_runner: NpxRunner | None = None,
    npx_bin: str | None = None,
    npx_runner: NpxRunner | None = None,
    prefer_npx: bool = True,
) -> dict[str, object]:
    """Install langfuse and migrate-to-langfuse via Microsoft apm (or npx/APM fallback) and prune duplicates."""
    home = user_home.resolve()
    is_local_override = Path(langfuse_skill_source).exists()
    resolved_apm = apm_bin if apm_bin is not None else shutil.which("apm")
    resolved_npx = npx_bin if npx_bin is not None else (shutil.which("npx.cmd") or shutil.which("npx"))

    used_channel = "apm-fallback"
    version = "latest"
    installed_hosts = list(hosts)

    use_microsoft_apm = (
        not is_local_override
        and (apm_runner is not None or (npx_runner is None and npx_bin is None and prefer_npx and bool(resolved_apm)))
    )
    if use_microsoft_apm:
        runner = apm_runner if apm_runner is not None else _default_npx_runner
        cmd = [resolved_apm or "apm", "install", "-g", "langfuse/skills", "--skill", "langfuse", "--skill", "migrate-to-langfuse"]
        try:
            rc, _, _ = runner(cmd)
            if rc == 0 or (home / ".agents" / "skills" / "langfuse" / "SKILL.md").is_file():
                used_channel = "microsoft-apm"
        except (OSError, subprocess.SubprocessError):
            used_channel = "apm-fallback"

    if used_channel == "apm-fallback" and prefer_npx and not is_local_override and resolved_npx:
        runner = npx_runner if npx_runner is not None else _default_npx_runner
        cmd = [
            resolved_npx,
            "--yes",
            "skills",
            "add",
            "langfuse/skills",
            "-g",
            "--skill",
            "langfuse",
            "migrate-to-langfuse",
            "-y",
            "--json",
        ]
        try:
            rc, out, _ = runner(cmd)
            if rc == 0 or (home / ".agents" / "skills" / "langfuse" / "SKILL.md").is_file():
                used_channel = "npx-agents-skills"
                if out.strip().startswith("{"):
                    try:
                        parsed: object = json.loads(out)
                        if isinstance(parsed, dict) and isinstance(parsed.get("version"), str):
                            version = str(parsed["version"])
                    except json.JSONDecodeError:
                        pass
        except (OSError, subprocess.SubprocessError):
            used_channel = "apm-fallback"

    if used_channel == "apm-fallback":
        pre_state = inspect_langfuse_skill_channels(user_home=home, repo_root=repo_root)
        raw_bundled = pre_state.get("mcp_bundled_hosts")
        mcp_bundled = {str(x) for x in raw_bundled} if isinstance(raw_bundled, list) else set()
        fallback_hosts = [h for h in hosts if h not in mcp_bundled] or list(hosts)
        apm_res = install_package(langfuse_skill_source, user_home=home, hosts=fallback_hosts, subskill=None)
        if not bool(apm_res.get("passed")):
            return apm_res
        version = str(apm_res.get("version") or "latest")
        raw_apm_hosts = apm_res.get("hosts")
        installed_hosts = [str(x) for x in raw_apm_hosts] if isinstance(raw_apm_hosts, list) else fallback_hosts

    dedupe_res = prune_duplicate_langfuse_projections(user_home=home, repo_root=repo_root)
    post_state = inspect_langfuse_skill_channels(user_home=home, repo_root=repo_root)
    return {
        "passed": True,
        "name": "langfuse",
        "version": version,
        "channel": used_channel,
        "skills": list(LANGFUSE_COMPANION_SKILLS),
        "hosts": installed_hosts,
        "pruned_duplicate_hosts": dedupe_res.get("pruned_hosts", []),
        "status": post_state,
    }
