"""Responsibility: Search cached APM marketplaces and skills.sh registry, and render compact CLI Markdown tables.
Public interface:
+-- render_hooks_list_markdown(vm)
+-- render_search_results_markdown(result)
+-- render_skills_list_markdown(vm)
`-- search_packages_and_skills(query)
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
import json
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request

_PREFERRED_MARKETS: tuple[str, ...] = ("nyssaai", "nyssaai-private", "jamaynor")
_SKILLS_SH_SEARCH_URL = "https://skills.sh/api/search"


def _read_json(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {str(k): v for k, v in loaded.items()} if isinstance(loaded, dict) else {}


def _default_http_get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "nyssa-agent-skills/apm-search"})
    with urllib.request.urlopen(req, timeout=4) as resp:  # noqa: S310
        return resp.read().decode("utf-8", errors="replace")


def _format_installs(count: int) -> str:
    if count >= 1000:
        return f"{count / 1000:.1f}K"
    return str(count)


def _installed_state_map(home: Path) -> dict[str, str]:
    state: dict[str, str] = {}
    agy_plugins = home / ".gemini" / "config" / "plugins"
    if agy_plugins.is_dir():
        for pdir in agy_plugins.iterdir():
            manifest = _read_json(pdir / "plugin.json")
            ver = str(manifest.get("version") or "").strip()
            if ver:
                state[pdir.name] = ver
                if (pdir / "skills").is_dir():
                    for sk in (pdir / "skills").iterdir():
                        if (sk / "SKILL.md").is_file():
                            state.setdefault(sk.name, ver)
    lock_txt = (home / ".apm" / "apm.lock.yaml").read_text(encoding="utf-8", errors="ignore") if (home / ".apm" / "apm.lock.yaml").is_file() else ""
    slock = _read_json(home / ".agents" / ".skill-lock.json")
    sl_skills = slock.get("skills") if isinstance(slock.get("skills"), dict) else {}
    if isinstance(sl_skills, dict):
        for slug in sl_skills:
            if f"name: {slug}" in lock_txt or f"alias: {slug}" in lock_txt:
                state.setdefault(str(slug), "apm")
            else:
                state.setdefault(str(slug), "!npx")
    return state


def search_packages_and_skills(
    query: str,
    *,
    user_home: Path,
    owner: str | None = None,
    limit: int = 10,
    http_get: Callable[[str], str] | None = None,
) -> dict[str, object]:
    """Search local APM marketplace caches and skills.sh, returning Microsoft apm install targets."""
    home = user_home.resolve()
    q_clean = query.strip()
    q_low = q_clean.lower()
    owner_low = owner.strip().lower() if owner and owner.strip() else ""
    installed = _installed_state_map(home)
    results: list[dict[str, object]] = []
    seen: set[tuple[str, str]] = set()

    cache_dir = home / ".apm" / "cache" / "marketplace"
    if cache_dir.is_dir():
        cands = sorted(
            [p for p in cache_dir.glob("*.json") if not p.name.endswith(".meta.json")],
            key=lambda p: (0 if p.stem in _PREFERRED_MARKETS else 1, p.stem),
        )
        for cand in cands:
            doc = _read_json(cand)
            plugins = doc.get("plugins")
            if not isinstance(plugins, list):
                continue
            for item in plugins:
                if not isinstance(item, dict):
                    continue
                pname = str(item.get("name") or "").strip()
                desc = str(item.get("description") or "")
                if not pname or (q_low and q_low not in pname.lower() and q_low not in desc.lower()):
                    continue
                if owner_low and owner_low not in cand.stem.lower() and owner_low not in str(item.get("repository") or "").lower():
                    continue
                key = (pname, cand.stem)
                if key in seen:
                    continue
                seen.add(key)
                results.append(
                    {
                        "name": pname,
                        "registry": cand.stem,
                        "provenance": "verified mkt",
                        "state": installed.get(pname, "-"),
                        "apm_target": f"{pname}@{cand.stem}",
                        "install_cmd": f"apm install -g {pname}@{cand.stem}",
                    }
                )

    offline_warning = ""
    if q_clean:
        fetcher = http_get if http_get is not None else _default_http_get
        url = f"{_SKILLS_SH_SEARCH_URL}?q={urllib.parse.quote(q_clean)}&limit={max(1, min(limit, 25))}"
        try:
            raw_body = fetcher(url)
            payload: object = json.loads(raw_body)
            skills_list = payload.get("skills") if isinstance(payload, dict) else None
            if isinstance(skills_list, list):
                for entry in skills_list:
                    if not isinstance(entry, dict):
                        continue
                    source = str(entry.get("source") or "").strip()
                    skill_id = str(entry.get("skillId") or entry.get("name") or "").strip()
                    if not source or not skill_id:
                        continue
                    repo_owner = source.split("/", 1)[0].lower()
                    if owner_low and repo_owner != owner_low:
                        continue
                    key = (skill_id, source)
                    if key in seen:
                        continue
                    seen.add(key)
                    installs = int(entry["installs"]) if isinstance(entry.get("installs"), int) else 0
                    is_vendor = repo_owner == q_low or repo_owner in skill_id.lower()
                    trust = f"{'vendor' if is_vendor else '3rd-party'} ({_format_installs(installs)})"
                    target = f"{source} --skill {skill_id}"
                    results.append(
                        {
                            "name": skill_id,
                            "registry": "skills.sh",
                            "provenance": trust,
                            "state": installed.get(skill_id, "-"),
                            "apm_target": target,
                            "install_cmd": f"apm install -g {target}",
                        }
                    )
        except (OSError, urllib.error.URLError, json.JSONDecodeError, ValueError) as exc:
            offline_warning = f"skills.sh search unavailable ({exc}); showing cached marketplaces only."

    return {
        "query": q_clean,
        "owner": owner or "",
        "count": len(results),
        "offline_warning": offline_warning,
        "results": results[: max(1, limit)],
    }


def render_search_results_markdown(result: Mapping[str, object]) -> str:
    """Render a narrow 5-column Markdown search table with Microsoft apm install targets."""
    rows = result.get("results")
    lines = [
        f"**Search:** `{result.get('query', '')}` (`{result.get('count', 0)}` matches)",
        "| Name | Mkt / Reg | Provenance / Trust | State | `apm install -g` Target |",
        "| :--- | :--- | :--- | :---: | :--- |",
    ]
    if isinstance(rows, list) and rows:
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            lines.append(
                f"| `{row.get('name', '')}` | `{row.get('registry', '')}` | {row.get('provenance', '')} | "
                f"`{row.get('state', '-')}` | `{row.get('apm_target', '')}` |"
            )
    else:
        lines.append("| *(no matches)* | - | - | - | - |")
    warn = str(result.get("offline_warning") or "").strip()
    if warn:
        lines.append(f"Note: {warn}")
    return "\n".join(lines)


def render_skills_list_markdown(vm: Mapping[str, object]) -> str:
    """Render a compact narrow Markdown table for apm.py skills list."""
    lines = [
        f"**Skills:** `{vm.get('enabled_count', 0)}/{vm.get('total_count', 0)} on` (`{vm.get('active_tokens', 0)}` tok)",
        "| Skill | Pkg | On | Tok |",
        "| :--- | :--- | :---: | :---: |",
    ]
    rows = vm.get("skills")
    if isinstance(rows, list):
        for row in rows:
            if isinstance(row, Mapping):
                lines.append(f"| `{row.get('name', '')}` | `{row.get('package', '')}` | `{'ON' if row.get('enabled') else 'OFF'}` | `{row.get('estimated_tokens', 0)}` |")
    return "\n".join(lines)


def render_hooks_list_markdown(vm: Mapping[str, object]) -> str:
    """Render a compact narrow Markdown table for apm.py hooks list."""
    lines = [
        f"**Hooks:** `{vm.get('active_hooks', 0)}/{vm.get('total_hooks', 0)} on`",
        "| Hook ID | Events | On | Hosts |",
        "| :--- | :--- | :---: | :--- |",
    ]
    plugins = vm.get("plugins")
    if isinstance(plugins, list):
        for pcard in plugins:
            if not isinstance(pcard, Mapping):
                continue
            hrows = pcard.get("hooks")
            if isinstance(hrows, list):
                for hrow in hrows:
                    if isinstance(hrow, Mapping):
                        evs = ",".join(str(e) for e in (hrow.get("events") or []))
                        hlist = ",".join(str(x) for x in (hrow.get("hosts") or [])) or "-"
                        lines.append(f"| `{hrow.get('hook_id', '')}` | `{evs}` | `{'ON' if hrow.get('effective_enabled') else 'OFF'}` | `{hlist}` |")
    return "\n".join(lines)
