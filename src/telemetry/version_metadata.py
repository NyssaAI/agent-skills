"""Responsibility: Resolve runtime plugin manifest versions, git HEAD SHAs, and secret-free trace baggage propagated to every OTLP span.
Public interface:
+-- TELEMETRY_EMITTER_VERSION
+-- TraceBaggageContext
+-- build_trace_baggage()
+-- discover_plugin_versions_and_shas(user_home, repo_root, self_plugin_root)
+-- normalize_host_slug(host_name)
`-- resolve_span_owner_plugin(obs_name, obs_input, obs_detail, obs_asset_path, primary_plugin, known_plugins)
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
from pathlib import Path
import re

TELEMETRY_EMITTER_VERSION = "1.1.0"

_SELF_PLUGIN_ROOT = Path(__file__).resolve().parents[2]
_MANIFEST_REL_PATHS: tuple[str, ...] = (
    "plugin.json",
    ".claude-plugin/plugin.json",
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
)
_HOST_PLUGIN_DIRS: tuple[str, ...] = (
    ".gemini/config/plugins",
    ".agents/plugins",
    ".claude/plugins",
    ".codex/plugins",
    ".cursor/plugins",
    ".openclaw/plugins",
    ".hermes/plugins",
)
_PF_SCRIPTS: frozenset[str] = frozenset({
    "product-factory_codegraph",
    "codegraph_explore",
    "codegraph_mcp.py",
    "codegraph-mcp.mjs",
    "validate_docs.py",
    "validate_docs.mjs",
    "configure_cli.py",
    "spec_cli.py",
    "design_cli.py",
    "standards_cli.py",
    "build_cli.py",
    "qa_cli.py",
    "qa_py_cli.py",
    "docs_cli.py",
    "publish_cli.py",
    "learn_cli.py",
    "ship_cli.py",
    "Plan Architect",
    "Plan Adversary",
})
_AS_SCRIPTS: frozenset[str] = frozenset({
    "apm.py",
    "otel_traces.py",
    "lint_style.py",
    "validate_vault.py",
    "file_ops.py",
    "triage_files.py",
})
_PB_SCRIPTS: frozenset[str] = frozenset({"waza_runner.py", "harness_sync.py", "migrate.py", "validate.py"})
_HEX_SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_PLUGIN_PATH_HINT_RE = re.compile(r"plugins[\\/]+([a-z0-9][a-z0-9_-]*)[\\/]+(?:skills|sub-agents|scripts)[\\/]")
_SKILL_PATH_HINT_RE = re.compile(r"(?:^|[\\/\"'` ])skills[\\/]+([a-z0-9][a-z0-9_-]*)[\\/]")


@dataclass(frozen=True)
class TraceBaggageContext:
    """Secret-free trace propagation context applied uniformly to root and all child OTLP spans."""

    trace_name: str
    release: str
    versions: Mapping[str, str]
    metadata_entries: tuple[tuple[str, str], ...]


def normalize_host_slug(host_name: str) -> str:
    """Normalize harness host identifiers to canonical Langfuse metadata labels."""
    raw = host_name.strip().lower()
    if raw in {"claude-code", "claude"}:
        return "claude"
    if raw in {"gemini-antigravity", "antigravity", "agy"}:
        return "antigravity"
    return raw or "unknown"


def _read_manifest_name_version(pkg_dir: Path) -> tuple[str, str]:
    for rel in _MANIFEST_REL_PATHS:
        m_file = pkg_dir / rel
        if not m_file.is_file():
            continue
        try:
            doc: object = json.loads(m_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(doc, dict):
            name = str(doc.get("name") or pkg_dir.name).strip()
            ver = str(doc.get("version") or "").strip()
            if name and ver and ver.lower() != "unknown":
                return name, ver
    return "", ""


def _read_git_head_sha(pkg_dir: Path) -> str:
    git_entry = pkg_dir / ".git"
    git_dir: Path | None = None
    if git_entry.is_dir():
        git_dir = git_entry
    elif git_entry.is_file():
        try:
            ptr = git_entry.read_text(encoding="utf-8", errors="ignore").strip()
            if ptr.startswith("gitdir:"):
                cand = (pkg_dir / ptr.split(":", 1)[1].strip()).resolve()
                if cand.is_dir():
                    git_dir = cand
        except OSError:
            git_dir = None
    if git_dir is None:
        return ""
    head_file = git_dir / "HEAD"
    if not head_file.is_file():
        return ""
    try:
        head_txt = head_file.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return ""
    if _HEX_SHA_RE.match(head_txt):
        return head_txt[:12].lower()
    if head_txt.startswith("ref:"):
        ref_rel = head_txt.split(":", 1)[1].strip()
        ref_file = git_dir / ref_rel
        if ref_file.is_file():
            try:
                sha = ref_file.read_text(encoding="utf-8", errors="ignore").strip()
                if _HEX_SHA_RE.match(sha):
                    return sha[:12].lower()
            except OSError:
                pass
        packed = git_dir / "packed-refs"
        if packed.is_file():
            try:
                for line in packed.read_text(encoding="utf-8", errors="ignore").splitlines():
                    parts = line.strip().split()
                    if len(parts) == 2 and parts[1] == ref_rel and _HEX_SHA_RE.match(parts[0]):
                        return parts[0][:12].lower()
            except OSError:
                pass
    return ""


def _scan_apm_lock_yaml(lock_path: Path) -> tuple[dict[str, str], dict[str, str]]:
    if not lock_path.is_file():
        return {}, {}
    versions: dict[str, str] = {}
    shas: dict[str, str] = {}
    cur: dict[str, str] = {}

    def _flush(entry: Mapping[str, str]) -> None:
        name = entry.get("name", "").strip()
        if not name:
            return
        is_plugin = entry.get("package_type") == "agent_plugin" or entry.get("repo_url", "").lower().startswith("nyssaai/")
        ver = entry.get("version", "").strip()
        sha = entry.get("resolved_commit", "").strip()
        if ver and ver.lower() != "unknown" and (is_plugin or name not in versions):
            versions[name] = ver
        if _HEX_SHA_RE.match(sha) and (is_plugin or name not in shas):
            shas[name] = sha[:12].lower()

    try:
        lines = lock_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return {}, {}
    for line in lines:
        if line.startswith("- repo_url:"):
            _flush(cur)
            cur = {"repo_url": line.split(":", 1)[1].strip().strip("'\"")}
        elif line.startswith("  ") and not line.startswith("    ") and ":" in line:
            k, v = line.strip().split(":", 1)
            cur[k.strip()] = v.strip().strip("'\"")
    _flush(cur)
    return versions, shas


def _overlay_plugin_dir(
    pkg_dir: Path,
    versions: dict[str, str],
    shas: dict[str, str],
    *,
    prefer_existing: bool = False,
) -> None:
    if not pkg_dir.is_dir():
        return
    p_name, p_ver = _read_manifest_name_version(pkg_dir)
    slug = p_name or pkg_dir.name
    if p_ver and (not prefer_existing or slug not in versions):
        versions[slug] = p_ver
    sha = _read_git_head_sha(pkg_dir)
    if sha and (not prefer_existing or slug not in shas):
        shas[slug] = sha


def discover_plugin_versions_and_shas(
    user_home: Path | None = None,
    repo_root: Path | None = None,
    self_plugin_root: Path | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    """Discover installed plugin SemVer versions and git HEAD SHAs from runtime manifests and APM lockfiles."""
    versions: dict[str, str] = {}
    shas: dict[str, str] = {}
    base_self = (self_plugin_root if self_plugin_root is not None else _SELF_PLUGIN_ROOT).resolve()
    _overlay_plugin_dir(base_self, versions, shas)
    if base_self.parent.is_dir():
        for sib in sorted(base_self.parent.iterdir()):
            if sib.is_dir() and not sib.name.startswith(".") and (sib / "plugin.json").is_file():
                _overlay_plugin_dir(sib, versions, shas)

    home = (user_home if user_home is not None else Path.home()).resolve()
    lock_vers, lock_shas = _scan_apm_lock_yaml(home / ".apm" / "apm.lock.yaml")
    versions.update(lock_vers)
    for k, v in lock_shas.items():
        shas.setdefault(k, v)

    for rel_parent in _HOST_PLUGIN_DIRS:
        parent = home / rel_parent
        if not parent.is_dir():
            continue
        for pkg_dir in sorted(parent.iterdir()):
            if pkg_dir.is_dir() and not pkg_dir.name.startswith("."):
                _overlay_plugin_dir(pkg_dir, versions, shas)

    if repo_root is not None and repo_root.resolve().is_dir():
        resolved_repo = repo_root.resolve()
        if any((resolved_repo / m).is_file() for m in _MANIFEST_REL_PATHS):
            # Never let an older workspace checkout overwrite the installed running plugin's version.
            _overlay_plugin_dir(resolved_repo, versions, shas, prefer_existing=True)
        else:
            repo_sha = _read_git_head_sha(resolved_repo)
            if repo_sha:
                shas.setdefault("__repo__", repo_sha)

    return versions, shas


def resolve_span_owner_plugin(
    obs_name: str,
    obs_input: str,
    obs_detail: str,
    obs_asset_path: str,
    primary_plugin: str,
    known_plugins: Sequence[str],
) -> str:
    """Resolve the plugin slug that owns an individual child observation span."""
    known_set = set(known_plugins) | {"agent-skills", "product-factory", "plugin-builder", "vps-operations", "langfuse"}
    # Check canonical script ownership first (even when obs_name is already prefixed like product-factory.tool.lint_style.py).
    candidate_names = [obs_name]
    if "." in obs_name:
        parts = obs_name.split(".")
        if len(parts) >= 3 and parts[0].strip() in known_set:
            candidate_names.append(".".join(parts[2:]))
    for cand in candidate_names:
        if cand in _AS_SCRIPTS:
            return "agent-skills"
        if cand in _PF_SCRIPTS or cand.endswith(("_cli.py", "_cli.mjs")):
            return "product-factory"
        if cand in _PB_SCRIPTS:
            return "plugin-builder"
    if "." in obs_name:
        prefix = obs_name.split(".", 1)[0].strip()
        if prefix in known_set:
            return prefix
    asset_leaf = Path(obs_asset_path).name if obs_asset_path else ""
    if asset_leaf in _PF_SCRIPTS or asset_leaf.endswith(("_cli.py", "_cli.mjs")):
        return "product-factory"
    if asset_leaf in _AS_SCRIPTS:
        return "agent-skills"
    if asset_leaf in _PB_SCRIPTS:
        return "plugin-builder"
    combined = f"{obs_asset_path} {obs_detail} {obs_input}"
    if "product-factory_codegraph" in combined or "codegraph_explore" in combined:
        return "product-factory"
    pm = _PLUGIN_PATH_HINT_RE.search(combined)
    if pm:
        return pm.group(1)
    sm = _SKILL_PATH_HINT_RE.search(combined)
    if sm:
        sk = sm.group(1)
        if sk.startswith("factory-"):
            return "product-factory"
        if sk in {"agent-package-manager", "agent-telemetry", "file-triage", "manage-file-operations", "manage-vault", "para-vault", "write-like-me"}:
            return "agent-skills"
        if sk == "plugin-builder":
            return "plugin-builder"
        if sk in {"langfuse", "migrate-to-langfuse"}:
            return "langfuse"
    return primary_plugin


def build_trace_baggage(
    *,
    trace_name: str,
    host_name: str,
    primary_plugin: str,
    active_plugins: Sequence[str],
    foundation_loaded: bool,
    user_home: Path | None = None,
    repo_root: Path | None = None,
) -> TraceBaggageContext:
    """Build secret-free propagated trace version, release, and top-level metadata attributes."""
    versions, shas = discover_plugin_versions_and_shas(user_home=user_home, repo_root=repo_root)
    session_set: set[str] = {p for p in active_plugins if p}
    session_set.add(primary_plugin)
    if foundation_loaded:
        session_set.add("agent-skills")

    release_parts = sorted(f"{slug}@{versions.get(slug, 'unknown')}" for slug in session_set)
    release_str = "+".join(release_parts)

    meta: list[tuple[str, str]] = [
        ("telemetry_version", TELEMETRY_EMITTER_VERSION),
        ("host", normalize_host_slug(host_name)),
    ]
    meta_plugins = set(session_set) | {"agent-skills"}
    for slug in sorted(meta_plugins):
        ver = versions.get(slug)
        if ver:
            safe_key = re.sub(r"[^a-z0-9]+", "_", slug.lower()).strip("_") + "_version"
            meta.append((safe_key, ver))

    git_sha = shas.get(primary_plugin) or shas.get("__repo__") or shas.get("agent-skills") or ""
    if git_sha:
        meta.append(("git_sha", git_sha))

    return TraceBaggageContext(
        trace_name=trace_name,
        release=release_str,
        versions=versions,
        metadata_entries=tuple(meta),
    )
