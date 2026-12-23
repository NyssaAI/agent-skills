"""Responsibility: Discover installed plugins across hosts, persist situation-based telemetry Capture Rules, and evaluate turn export eligibility.
Public interface:
+-- CaptureRules
+-- VALID_CAPTURE_WHEN
+-- build_skill_to_plugin_map(user_home, repo_root)
+-- configure_capture_rules()
+-- discover_installed_plugins(user_home, repo_root)
+-- load_capture_rules(user_home, repo_root)
`-- should_export_turn()
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
from pathlib import Path

from package_manager.host_inventory import discover_external_installed_packages, resolve_installed_host_plugin_dir
from package_manager.lockfile import load_lockfile
from telemetry.otel_config import APPLICATION_NAME

VALID_CAPTURE_WHEN: tuple[str, ...] = ("plugin-used", "errors-only", "all-turns")
VALID_CAPTURE_DETAIL: tuple[str, ...] = ("debug", "metadata-only")

_HOST_PLUGIN_PARENTS: tuple[str, ...] = (
    ".gemini/config/plugins",
    ".agents/plugins",
    ".claude/plugins",
    ".codex/plugins",
    ".cursor/plugins",
    ".openclaw/plugins",
    ".hermes/plugins",
)

_BUILTIN_SKILL_PLUGIN_HINTS: dict[str, str] = {
    "agent-package-manager": "agent-skills",
    "agent-telemetry": "agent-skills",
    "manage-file-operations": "agent-skills",
    "manage-vault": "agent-skills",
    "para-vault": "agent-skills",
    "write-like-me": "agent-skills",
    "plugin-builder": "plugin-builder",
    "langfuse": "langfuse",
}


@dataclass(frozen=True)
class CaptureRules:
    """Layered situation-targeting rules controlling when telemetry exports fire."""

    configured: bool = False
    when: str = "all-turns"
    watch_plugins: tuple[str, ...] = ()
    watch_skills: tuple[str, ...] = ()
    exclude_paths: tuple[str, ...] = ()
    capture_detail: str = "debug"

    @property
    def filters_transcripts(self) -> bool:
        """Return True when historical or live turns are filtered by plugin, skill, or error outcome."""
        return self.when != "all-turns" or bool(self.watch_plugins) or bool(self.watch_skills)


def discover_installed_plugins(user_home: Path, repo_root: Path | None = None) -> list[dict[str, object]]:
    """Scan APM lockfiles and host plugin directories to list all installed plugins and their skills."""
    home = user_home.resolve()
    plugins: dict[str, set[str]] = {}

    locks = load_lockfile(home)
    for pkg_name in locks:
        plugins.setdefault(pkg_name, set())

    scan_roots = [home / rel for rel in _HOST_PLUGIN_PARENTS]
    if repo_root is not None:
        resolved_repo = repo_root.resolve()
        scan_roots.extend([resolved_repo / ".agents" / "plugins", resolved_repo / ".hermes" / "plugins"])
        if (resolved_repo / "plugin.json").is_file() and (resolved_repo / "skills").is_dir():
            try:
                p_doc: object = json.loads((resolved_repo / "plugin.json").read_text(encoding="utf-8"))
                if isinstance(p_doc, dict) and isinstance(p_doc.get("name"), str):
                    p_slug = str(p_doc["name"]).strip()
                    skill_set = plugins.setdefault(p_slug, set())
                    for sk_md in (resolved_repo / "skills").glob("*/SKILL.md"):
                        skill_set.add(sk_md.parent.name)
            except (OSError, json.JSONDecodeError):
                pass

    for parent in scan_roots:
        if not parent.is_dir():
            continue
        for pkg_dir in sorted(parent.iterdir()):
            if not pkg_dir.is_dir() or pkg_dir.name.startswith("."):
                continue
            skills_dir = pkg_dir / "skills"
            if not skills_dir.is_dir():
                continue
            found_skills = [sk.parent.name for sk in sorted(skills_dir.glob("*/SKILL.md"))]
            if found_skills or (pkg_dir / "plugin.json").is_file():
                bucket = plugins.setdefault(pkg_dir.name, set())
                bucket.update(found_skills)

    for ext in discover_external_installed_packages(home):
        ext_name = str(ext.get("name") or "").strip()
        if not ext_name:
            continue
        bucket = plugins.setdefault(ext_name, set())
        for h_slug in ("antigravity", "claude-code", "codex", "copilot"):
            p_dir = resolve_installed_host_plugin_dir(home, h_slug, ext_name)
            if p_dir is not None and (p_dir / "skills").is_dir():
                bucket.update(sk.parent.name for sk in sorted((p_dir / "skills").glob("*/SKILL.md")))
                break

    out: list[dict[str, object]] = []
    for name in sorted(plugins):
        sorted_skills = sorted(plugins[name])
        out.append(
            {
                "name": name,
                "skills": sorted_skills,
                "skill_count": len(sorted_skills),
            }
        )
    return out


def build_skill_to_plugin_map(user_home: Path, repo_root: Path | None = None) -> dict[str, str]:
    """Map every known and installed skill name to its owning plugin name."""
    mapping = dict(_BUILTIN_SKILL_PLUGIN_HINTS)
    for item in discover_installed_plugins(user_home, repo_root=repo_root):
        p_name = str(item.get("name") or "")
        raw_skills = item.get("skills")
        if p_name and isinstance(raw_skills, list):
            for sk in raw_skills:
                mapping[str(sk)] = p_name
    return mapping


def _clean_str_tuple(raw: object) -> tuple[str, ...]:
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
        return ()
    seen: list[str] = []
    for item in raw:
        val = str(item).strip()
        if val and val not in seen:
            seen.append(val)
    return tuple(seen)


def load_capture_rules(user_home: Path, repo_root: Path | None = None) -> CaptureRules:
    """Load layered situation-targeting Capture Rules from Global and optional Project config.json."""
    roots = [user_home.resolve() / ".nyssa-ai"]
    if repo_root is not None and repo_root.resolve() != user_home.resolve():
        roots.append(repo_root.resolve() / ".nyssa-ai")

    merged_targeting: dict[str, object] = {}
    has_targeting = False
    for root in roots:
        cfg_path = root / APPLICATION_NAME / "config.json"
        if not cfg_path.is_file():
            continue
        try:
            loaded: object = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(loaded, dict) or not isinstance(loaded.get("telemetry"), dict):
            continue
        tel = loaded["telemetry"]
        assert isinstance(tel, dict)
        if isinstance(tel.get("when"), str) and str(tel["when"]).strip() in VALID_CAPTURE_WHEN:
            merged_targeting["when"] = str(tel["when"]).strip()
            has_targeting = True
        raw_tgt = tel.get("targeting")
        if isinstance(raw_tgt, Mapping):
            has_targeting = True
            for k, v in raw_tgt.items():
                merged_targeting[str(k)] = v

    if not has_targeting:
        return CaptureRules(configured=False, when="all-turns")

    when_val = str(merged_targeting.get("when") or "plugin-used").strip()
    if when_val not in VALID_CAPTURE_WHEN:
        when_val = "plugin-used"
    detail_val = str(merged_targeting.get("captureDetail") or "debug").strip().lower()
    if detail_val not in VALID_CAPTURE_DETAIL:
        detail_val = "debug"
    return CaptureRules(
        configured=True,
        when=when_val,
        watch_plugins=_clean_str_tuple(merged_targeting.get("watchPlugins")),
        watch_skills=_clean_str_tuple(merged_targeting.get("watchSkills")),
        exclude_paths=_clean_str_tuple(merged_targeting.get("excludePaths")),
        capture_detail=detail_val,
    )


def configure_capture_rules(
    *,
    user_home: Path,
    when: str = "plugin-used",
    watch_plugins: Sequence[str] = (),
    watch_skills: Sequence[str] = (),
    exclude_paths: Sequence[str] = (),
    capture_detail: str = "debug",
    target_scope_root: Path | None = None,
) -> dict[str, object]:
    """Persist situation-targeting Capture Rules in Global (or explicit Project) config.json."""
    clean_when = when.strip().lower()
    if clean_when not in VALID_CAPTURE_WHEN:
        raise ValueError(f"Unsupported capture mode '{when}'. Choose from: {', '.join(VALID_CAPTURE_WHEN)}")
    clean_detail = capture_detail.strip().lower()
    if clean_detail not in VALID_CAPTURE_DETAIL:
        raise ValueError(f"Unsupported capture detail '{capture_detail}'. Choose from: {', '.join(VALID_CAPTURE_DETAIL)}")

    base_root = (target_scope_root or user_home).resolve()
    cfg_path = base_root / ".nyssa-ai" / APPLICATION_NAME / "config.json"
    doc: dict[str, object] = {}
    if cfg_path.is_file():
        try:
            loaded: object = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                doc = {str(k): v for k, v in loaded.items()}
        except (OSError, json.JSONDecodeError):
            doc = {}

    raw_tel = doc.get("telemetry")
    tel: dict[str, object] = {str(k): v for k, v in raw_tel.items()} if isinstance(raw_tel, dict) else {}
    targeting_obj: dict[str, object] = {
        "when": clean_when,
        "captureDetail": clean_detail,
        "watchPlugins": list(_clean_str_tuple(list(watch_plugins))),
        "watchSkills": list(_clean_str_tuple(list(watch_skills))),
        "excludePaths": list(_clean_str_tuple(list(exclude_paths))),
    }
    tel["targeting"] = targeting_obj
    doc["telemetry"] = tel
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return {
        "passed": True,
        "config_path": str(cfg_path),
        "targeting": targeting_obj,
    }


def _is_excluded_cwd(cwd: Path | None, exclude_paths: Sequence[str]) -> bool:
    if cwd is None or not exclude_paths:
        return False
    resolved_cwd = cwd.resolve()
    cwd_lower = str(resolved_cwd).replace("\\", "/").rstrip("/").lower()
    for raw_excl in exclude_paths:
        if not raw_excl.strip():
            continue
        resolved_excl = Path(raw_excl.strip()).expanduser().resolve()
        excl_lower = str(resolved_excl).replace("\\", "/").rstrip("/").lower()
        if cwd_lower == excl_lower or cwd_lower.startswith(excl_lower + "/"):
            return True
    return False


def should_export_turn(
    *,
    rules: CaptureRules,
    active_plugins: Sequence[str],
    active_skills: Sequence[str],
    has_error: bool,
    cwd: Path | None = None,
    env_override: str = "",
) -> tuple[bool, str]:
    """Evaluate whether a turn or transcript matches the user's configured Capture Rules."""
    clean_env = env_override.strip().lower()
    if clean_env == "all":
        return True, "env_all_turns"

    if _is_excluded_cwd(cwd, rules.exclude_paths):
        return False, "excluded_path"

    has_watch_filter = bool(rules.watch_plugins) or bool(rules.watch_skills)
    if has_watch_filter:
        plugin_hit = bool(set(rules.watch_plugins) & set(active_plugins))
        skill_hit = bool(set(rules.watch_skills) & set(active_skills))
        matched_target = plugin_hit or skill_hit
    else:
        matched_target = bool(active_plugins) or bool(active_skills)

    if rules.when == "all-turns":
        if has_watch_filter and not matched_target and (active_plugins or active_skills):
            return False, "unwatched_plugin"
        return True, "all_turns"

    if rules.when == "errors-only":
        if not has_error:
            return False, "no_error"
        if has_watch_filter and not matched_target:
            return False, "error_outside_watched_plugins"
        return True, "matched_error"

    # Default targeted mode: "plugin-used"
    if not matched_target:
        return False, "no_watched_plugin"
    return True, "matched_plugin"
