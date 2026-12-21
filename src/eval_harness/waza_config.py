"""Responsibility: Resolve Waza runner configuration, suite tasks, candidate digests, and skill paths.
Public interface:
+-- HOST_AGENT_EXECUTORS
+-- ROOT
+-- SAFE_SKILL_NAME_RE
+-- SUPPORTED_EXECUTORS
+-- WAZA_CLI_EXECUTORS
+-- WazaResolvedConfig
+-- resolve_plugin_root(raw_path)
`-- resolve_waza_config(repo_root, cli_executor, cli_models, cli_judge_model, user_home, plugin_name)
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from types import ModuleType
from typing import TypedDict

class WazaResolvedConfig(TypedDict):
    executor: str
    models: list[str]
    judgeModel: str | None
    source: str


ROOT = Path(__file__).resolve().parents[2]
HOST_AGENT_EXECUTORS = {"antigravity", "claude-code", "codex", "cursor", "hermes"}
WAZA_CLI_EXECUTORS = {"copilot-sdk", "mock"}
SUPPORTED_EXECUTORS = HOST_AGENT_EXECUTORS | WAZA_CLI_EXECUTORS
SAFE_SKILL_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")


def _resolve_validate_script() -> Path:
    sibling = Path(__file__).resolve().parent / "validate.py"
    if sibling.is_file():
        return sibling
    for rel in ("scripts/validate.py", "skills/plugin-builder/scripts/validate.py"):
        cand = ROOT / rel
        if cand.is_file():
            return cand
    return ROOT / "scripts/validate.py"


def _load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module '{name}' from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_yaml_file(path: Path, validate_mod: ModuleType) -> dict[str, object]:
    loader = getattr(validate_mod, "load_yaml_text", None) or getattr(validate_mod, "_load_yaml_text")
    doc = loader(path.read_text(encoding="utf-8-sig"))
    if not isinstance(doc, dict):
        raise ValueError(f"Expected YAML mapping in {path}")
    return doc


def _dump_yaml_or_json_compatible(doc: dict) -> str:
    """Write valid YAML (JSON is a strict YAML 1.2 subset when PyYAML is absent)."""
    try:
        import yaml

        return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True)
    except ImportError:
        return json.dumps(doc, indent=2) + "\n"


def resolve_waza_config(
    repo_root: Path,
    *,
    cli_executor: str | None = None,
    cli_models: list[str] | None = None,
    cli_judge_model: str | None = None,
    user_home: Path | None = None,
    plugin_name: str = "plugin-builder",
) -> WazaResolvedConfig:
    """Resolve layered Waza execution config: user_home -> repo_root -> CLI overrides (`null` resets)."""
    defaults = {
        "executor": "antigravity",
        "models": ["default"],
        "judgeModel": None,
    }
    effective = dict(defaults)
    home = (user_home or Path.home()).resolve()
    layers = [
        ("user", home / ".nyssa-ai" / plugin_name / "config.json"),
        ("project", repo_root.resolve() / ".nyssa-ai" / plugin_name / "config.json"),
    ]
    source = "default"
    for layer_name, cfg_path in layers:
        if not cfg_path.is_file():
            continue
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or raw.get("schema_version") != 1:
            raise ValueError(f"Invalid {layer_name} config layer: {cfg_path}")
        if "waza" not in raw:
            continue
        waza_cfg = raw["waza"]
        if waza_cfg is None:
            effective = dict(defaults)
            source = f"{layer_name}-reset"
            continue
        if not isinstance(waza_cfg, dict):
            raise ValueError(f"Invalid 'waza' block in {layer_name} config: {cfg_path}")
        for key, default_val in defaults.items():
            if key not in waza_cfg:
                continue
            val = waza_cfg[key]
            if val is None:
                effective[key] = list(default_val) if isinstance(default_val, list) else default_val
            else:
                effective[key] = val
        source = layer_name

    if cli_executor:
        effective["executor"] = cli_executor
        source = "task"
    if cli_models:
        effective["models"] = list(cli_models)
        source = "task"
    if cli_judge_model:
        effective["judgeModel"] = cli_judge_model
        source = "task"

    executor = str(effective["executor"])
    if executor not in SUPPORTED_EXECUTORS:
        raise ValueError(f"Unsupported executor {executor!r}; expected one of {sorted(SUPPORTED_EXECUTORS)}")
    models = effective["models"]
    if not isinstance(models, list) or not models or not all(isinstance(m, str) and m.strip() for m in models):
        raise ValueError("Resolved 'models' must be a non-empty list of model identifiers")
    judge_val = effective["judgeModel"]
    if judge_val is not None and (not isinstance(judge_val, str) or not judge_val.strip()):
        raise ValueError("Resolved 'judgeModel' must be null or a non-empty model string")
    return {
        "executor": executor,
        "models": [m.strip() for m in models],
        "judgeModel": judge_val.strip() if isinstance(judge_val, str) else None,
        "source": source,
    }


def _candidate_sha256_for_repo(repo_root: Path) -> str:
    report_sh = repo_root / "evals/report.py"
    if report_sh.is_file():
        res = subprocess.run(
            [sys.executable, str(report_sh), "hash", "--repo-root", str(repo_root)],
            cwd=repo_root,
            capture_output=True,
            text=True,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            check=False,
        )
        digest = res.stdout.strip()
        if res.returncode == 0 and re.fullmatch(r"[0-9a-f]{64}", digest):
            return digest
    excluded = {
        ".temp",
        ".git",
        "__pycache__",
        "results",
        "attempts",
        "evidence",
        "reports",
        ".nyssa-ai",
        ".nyssaai",
        ".nyssa",
    }
    paths: list[Path] = []
    for top in (
        "skills",
        "sub-agents",
        "rules",
        "commands",
        "scripts",
        "harness-adapters",
        "hooks",
        "docs",
        ".claude-plugin",
        ".codex-plugin",
        ".cursor-plugin",
        ".tessl-plugin",
        ".github",
        "test",
        "evals",
    ):
        top_dir = repo_root / top
        if top_dir.exists():
            paths.extend(top_dir.rglob("*"))
    paths.extend(
        repo_root / name
        for name in (
            "plugin.json",
            "gemini-extension.json",
            "AGENTS.md",
            "CLAUDE.md",
            "GEMINI.md",
            "README.md",
            "CHANGELOG.md",
            ".gitignore",
            ".gitattributes",
            ".waza.yaml",
            "LICENSE",
        )
    )
    inv: dict[str, str] = {}
    for fpath in sorted(set(paths)):
        if not fpath.is_file() or fpath.is_symlink() or fpath.name == "LATEST.md":
            continue
        if any(part in excluded for part in fpath.relative_to(repo_root).parts):
            continue
        raw = fpath.read_bytes()
        if (
            fpath.suffix.lower()
            in {".md", ".py", ".json", ".yaml", ".yml", ".txt", ".toml", ".mjs", ".js", ".sh", ".ps1"}
            or fpath.name in {"LICENSE", ".gitignore", ".gitattributes"}
        ):
            raw = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        inv[fpath.relative_to(repo_root).as_posix()] = hashlib.sha256(raw).hexdigest()
    data = json.dumps(inv, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _suite_sha256(suite_dir: Path, suite_file: Path, task_files: list[Path]) -> str:
    digest = hashlib.sha256()
    for fpath in [suite_file, *sorted(task_files)]:
        rel = fpath.relative_to(suite_dir).as_posix().encode("utf-8")
        raw = fpath.read_bytes().replace(b"\r\n", b"\n")
        digest.update(rel + b"\0" + raw + b"\0")
    return digest.hexdigest()


def _resolve_suite_tasks(suite_dir: Path, suite_doc: dict, default_glob: str) -> list[Path]:
    raw_patterns = suite_doc.get("tasks")
    patterns = (
        [p for p in raw_patterns if isinstance(p, str) and p.strip()]
        if isinstance(raw_patterns, list) and raw_patterns
        else [default_glob]
    )
    resolved: list[Path] = []
    seen: set[Path] = set()
    for pat in patterns:
        for matched in sorted(suite_dir.glob(pat)):
            if matched.is_file() and matched not in seen:
                seen.add(matched)
                resolved.append(matched)
    return resolved


def _safe_slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", value.strip()).strip("-") or "default"


def _normalize_skill_name(raw_skill: str | None) -> str | None:
    """Accept '<name>', 'skills/<name>', or 'skills/<name>/SKILL.md' interchangeably while rejecting path traversal."""
    if raw_skill is None:
        return None
    cleaned = raw_skill.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    cleaned = cleaned.strip("/")
    if cleaned.endswith("/SKILL.md"):
        cleaned = cleaned[: -len("/SKILL.md")]
    if cleaned.startswith("skills/"):
        cleaned = cleaned[len("skills/") :]
    cleaned = cleaned.strip("/")
    if not cleaned:
        return None
    if cleaned in {".", ".."} or ".." in cleaned or "/" in cleaned or "\\" in cleaned or ":" in cleaned or not SAFE_SKILL_NAME_RE.match(cleaned):
        raise ValueError(f"Unsafe skill identifier {raw_skill!r}")
    return cleaned


def _require_safe_skill_name(skill: str) -> str:
    norm = _normalize_skill_name(skill)
    if not norm:
        raise ValueError(f"Empty or invalid skill identifier {skill!r}")
    return norm


def resolve_plugin_root(raw_path: Path) -> Path:
    p = Path(raw_path)
    if not p.exists():
        return p
    cand = p.resolve()
    if cand.is_file():
        cand = cand.parent
    if (cand / "plugin.json").is_file() or (cand / "assembly.json").is_file() or (cand / "plugin.yaml").is_file():
        return cand
    curr = cand
    for _ in range(4):
        parent = curr.parent
        if parent == curr:
            break
        if (parent / "assembly.json").is_file() or (parent / "plugin.yaml").is_file() or (parent / "plugin.json").is_file():
            rel_parts = cand.relative_to(parent).parts
            if rel_parts and rel_parts[0] in {"skills", "sub-agents", "agents"} and ".temp" not in rel_parts:
                return parent
        curr = parent
    return p
