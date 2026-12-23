"""Responsibility: Parse local APM lockfiles, marketplace caches, git dev-ahead state, and render inventory Markdown tables.
Public interface:
+-- count_broken_symlinks(home)
+-- extract_skill_version(skill_dir, lock_entry, slock_entry)
+-- format_plugin_contents(plugin_dir)
+-- is_dev_repo_ahead(dev_repos_root, pkg_name, installed_ver)
+-- load_marketplace_map(home)
+-- parse_apm_lock(lock_path)
+-- read_json_dict(path)
`-- render_machine_inventory_markdown(inventory)
"""

from __future__ import annotations

from collections.abc import Mapping
import json
from pathlib import Path
import re
import subprocess

_PREFERRED_MARKETS: tuple[str, ...] = ("nyssaai", "nyssaai-private", "jamaynor")
_AGENT_COL_LABELS: dict[str, str] = {
    "claude": "claude",
    "gemini-antigravity": "antigrav",
    "codex": "codex",
    "copilot": "copilot",
    "hermes": "hermes",
    "cursor": "cursor",
}


def read_json_dict(path: Path) -> dict[str, object]:
    """Read a JSON object from path, returning an empty dict on error."""
    if not path.is_file():
        return {}
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {str(k): v for k, v in loaded.items()} if isinstance(loaded, dict) else {}


def parse_apm_lock(lock_path: Path) -> tuple[str, dict[str, dict[str, str]]]:
    """Parse apm_version and dependency entries from ~/.apm/apm.lock.yaml."""
    if not lock_path.is_file():
        return "unknown", {}
    apm_ver = "unknown"
    entries: dict[str, dict[str, str]] = {}
    cur: dict[str, str] | None = None
    for raw in lock_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if raw.startswith("apm_version:"):
            apm_ver = raw.split(":", 1)[1].strip().strip("'\"")
            continue
        if raw.startswith("- repo_url:"):
            if cur is not None:
                key = cur.get("alias") or cur.get("name") or cur.get("repo_slug", "")
                if key:
                    entries[key] = cur
            repo_val = raw.split(":", 1)[1].strip().strip("'\"")
            cur = {"repo_url": repo_val, "repo_slug": repo_val.rstrip("/").split("/")[-1]}
            continue
        if cur is not None and raw.startswith("  ") and not raw.startswith("    ") and ":" in raw:
            k, v = raw.strip().split(":", 1)
            if k in {"name", "alias", "version", "resolved_commit", "content_hash", "source", "local_path", "package_type"}:
                cur[k] = v.strip().strip("'\"")
    if cur is not None:
        key = cur.get("alias") or cur.get("name") or cur.get("repo_slug", "")
        if key:
            entries[key] = cur
    return apm_ver, entries


def load_marketplace_map(home: Path) -> tuple[list[str], dict[str, str]]:
    """Return (preferred_marketplaces, plugin_name -> marketplace_slug) from local caches."""
    mapping: dict[str, str] = {}
    installed_claude = read_json_dict(home / ".claude" / "plugins" / "installed_plugins.json").get("plugins")
    if isinstance(installed_claude, dict):
        for key in installed_claude:
            if "@" in str(key):
                pname, mkt = str(key).split("@", 1)
                mapping[pname] = mkt
    cache_dir = home / ".apm" / "cache" / "marketplace"
    marketplaces: list[str] = []
    if cache_dir.is_dir():
        cands = sorted(
            [p for p in cache_dir.glob("*.json") if not p.name.endswith(".meta.json")],
            key=lambda p: (0 if p.stem in _PREFERRED_MARKETS else 1, _PREFERRED_MARKETS.index(p.stem) if p.stem in _PREFERRED_MARKETS else 99, p.stem),
        )
        for cand in cands:
            if cand.stem in _PREFERRED_MARKETS:
                marketplaces.append(cand.stem)
            plugins = read_json_dict(cand).get("plugins")
            if isinstance(plugins, list):
                for item in plugins:
                    if isinstance(item, dict) and isinstance(item.get("name"), str):
                        mapping.setdefault(str(item["name"]), cand.stem)
    return marketplaces, mapping


def is_dev_repo_ahead(dev_repos_root: Path, pkg_name: str, installed_ver: str) -> bool:
    """Return True when a local /srv/repos/NyssaAI/<pkg> checkout is ahead of v<installed_ver>."""
    repo_dir = dev_repos_root / pkg_name
    git_dir = repo_dir / ".git"
    if not git_dir.is_dir() or not installed_ver:
        return False
    head_raw = (git_dir / "HEAD").read_text(encoding="utf-8", errors="ignore").strip() if (git_dir / "HEAD").is_file() else ""
    head_sha = ""
    if head_raw.startswith("ref: "):
        ref_file = git_dir / head_raw[5:].strip()
        if ref_file.is_file():
            head_sha = ref_file.read_text(encoding="utf-8", errors="ignore").strip()
    elif len(head_raw) >= 7:
        head_sha = head_raw
    tag_name = f"v{installed_ver.lstrip('v')}"
    tag_sha = ""
    tag_file = git_dir / "refs" / "tags" / tag_name
    if tag_file.is_file():
        tag_sha = tag_file.read_text(encoding="utf-8", errors="ignore").strip()
    elif (git_dir / "packed-refs").is_file():
        for line in (git_dir / "packed-refs").read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.endswith(f" refs/tags/{tag_name}"):
                tag_sha = line.split()[0].strip()
                break
    if head_sha and tag_sha and head_sha != tag_sha:
        return True
    repo_ver = str(read_json_dict(repo_dir / "plugin.json").get("version") or "").strip()
    if repo_ver and repo_ver != installed_ver:
        return True
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_dir), "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        return proc.returncode == 0 and bool(proc.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return False


def format_plugin_contents(plugin_dir: Path | None) -> str:
    """Summarize skills, hooks, sub-agents, and MCP servers inside a plugin directory."""
    if plugin_dir is None or not plugin_dir.is_dir():
        return "-"
    parts: list[str] = []
    sk = len(list((plugin_dir / "skills").glob("*/SKILL.md"))) if (plugin_dir / "skills").is_dir() else 0
    if sk:
        parts.append(f"{sk}sk")
    hk = 0
    for hf in (plugin_dir / "hooks.json", plugin_dir / "hooks" / "hooks.json"):
        if hf.is_file():
            hk = max(hk, len(re.findall(r'"command"\s*:', hf.read_text(encoding="utf-8", errors="ignore"))))
    if hk:
        parts.append(f"{hk}hk")
    ag = len(list((plugin_dir / "sub-agents").glob("*.md"))) if (plugin_dir / "sub-agents").is_dir() else 0
    if ag:
        parts.append(f"{ag}ag")
    manifest = read_json_dict(plugin_dir / "plugin.json")
    mcp = len(manifest["mcpServers"]) if isinstance(manifest.get("mcpServers"), dict) else 0
    if mcp:
        parts.append(f"{mcp}mcp")
    return " ".join(parts) or "1plg"


def extract_skill_version(skill_dir: Path, lock_entry: Mapping[str, str], slock_entry: Mapping[str, object]) -> str:
    """Resolve SemVer, commit SHA, or content hash for a standalone skill directory."""
    ver = str(lock_entry.get("version") or "").strip()
    if ver and ver.lower() != "unknown":
        return ver
    skill_md = skill_dir / "SKILL.md"
    if skill_md.is_file():
        head = "\n".join(skill_md.read_text(encoding="utf-8", errors="ignore").splitlines()[:20])
        m = re.search(r"\b(\d+\.\d+\.\d+)\b", head)
        if m:
            return m.group(1)
    commit = str(lock_entry.get("resolved_commit") or slock_entry.get("commit") or "").strip()
    if commit:
        return f"@{commit[:6]}"
    chash = str(lock_entry.get("content_hash") or "").replace("sha256:", "").strip()
    if chash:
        return f"#{chash[:6]}"
    fhash = str(slock_entry.get("skillFolderHash") or "").strip()
    return f"#{fhash[:6]}" if fhash else "unknown"


def count_broken_symlinks(home: Path) -> int:
    """Count dangling symlinks across standard host skill directories."""
    broken = 0
    for rel in (".claude/skills", ".gemini/config/skills", ".agents/skills", ".hermes/skills"):
        d = home / rel
        if d.is_dir():
            for child in d.iterdir():
                if child.is_symlink() and not child.exists():
                    broken += 1
    return broken


def render_machine_inventory_markdown(inventory: Mapping[str, object]) -> str:
    """Render the 2-block narrow 9-column machine inventory table for non-scrolling terminals."""
    mkts = ", ".join(f"`{m}`" for m in (inventory.get("marketplaces") or [])) if isinstance(inventory.get("marketplaces"), list) else "-"
    header = (
        f"**APM:** `{inventory.get('apm_version', 'unknown')}` (`{inventory.get('scope', 'Global')}`) | "
        f"**Mkts:** {mkts or 'none'} | **Skills:** `{inventory.get('skills_enabled', 0)} on` | "
        f"**Hooks:** `{inventory.get('hooks_active', 0)}/{inventory.get('hooks_total', 0)} on`"
    )
    raw_agents = inventory.get("agents")
    agents = [a for a in raw_agents if isinstance(a, Mapping)] if isinstance(raw_agents, list) else []
    agent_cols: list[tuple[str, str]] = []
    for a in agents:
        aname = str(a.get("name") or "")
        lbl = _AGENT_COL_LABELS.get(aname, aname)
        suffix = "*" if str(a.get("treatment") or "") == "apm-managed" else "(ro)"
        agent_cols.append((aname, f"`{lbl}{suffix}`"))

    col_hdr = "| Name | Mkt | Lock | " + " | ".join(lbl for _, lbl in agent_cols) + " | Contents |"
    col_sep = "| :--- | :--- | :--- | " + " | ".join(":---:" for _ in agent_cols) + " | :--- |"

    def _fmt_rows(rows_obj: object) -> list[str]:
        out: list[str] = []
        if not isinstance(rows_obj, list):
            return out
        for row in rows_obj:
            if not isinstance(row, Mapping):
                continue
            hmap = row.get("hosts") if isinstance(row.get("hosts"), Mapping) else {}
            cells = [f"`{hmap.get(aname, '-')}`" for aname, _ in agent_cols]
            out.append(f"| `{row.get('name', '')}` | `{row.get('mkt', '-')}` | `{row.get('lock', '-')}` | " + " | ".join(cells) + f" | `{row.get('contents', '-')}` |")
        return out

    lines = [header, "", "**1. Shared & Marketplace Plugins** (`*` = `apm-managed`)", col_hdr, col_sep, *(_fmt_rows(inventory.get("shared_plugins")) or ["| *(none)* | - | - | " + " | ".join("-" for _ in agent_cols) + " | - |"])]
    standalone_lines = _fmt_rows(inventory.get("standalone_items"))
    if standalone_lines:
        lines.extend(["", "**2. Standalone Skills & Host-Only Plugins** (`!` = provenance gap)", col_hdr, col_sep, *standalone_lines])

    alerts = inventory.get("alerts") if isinstance(inventory.get("alerts"), Mapping) else {}
    lines.append("")
    lines.append(
        f"**Alerts:** `{alerts.get('provenance', 0)}` provenance · `{alerts.get('drift', 0)}` host drift · "
        f"`{alerts.get('broken_links', 0)}` broken links · `{alerts.get('dev_ahead', 0)}` `+dev`."
    )
    return "\n".join(lines)
