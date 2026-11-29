"""Responsibility: Resolve active Writing Voice Profile bundles and layered deterministic lint configurations.
Public interface:
+-- config(config_path, repo_root, user_home, default_rules_path)
+-- load_lint_config(config_path, repo_root, user_home, default_rules_path)
+-- merge_rule_configs(base, override)
`-- resolve_profile_bundle(explicit_profile, repo_root, user_home, default_profile_dir)
"""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

from writing_voice.lint_report import (
    BUILTIN_DEFAULT_CONFIG,
    DEFAULT_LINT_RULES_PATH,
    DEFAULT_PROFILE_DIR,
)


def resolve_profile_bundle(
    *,
    explicit_profile: Path | None = None,
    repo_root: Path | None = None,
    user_home: Path | None = None,
    default_profile_dir: Path | None = None,
) -> dict[str, object]:
    """Resolve the active Writing Voice Profile bundle with fallback to shipped default."""
    shipped_dir = (default_profile_dir or DEFAULT_PROFILE_DIR).resolve()

    candidates: list[tuple[str, Path]] = []
    if explicit_profile is not None:
        candidates.append(("explicit", explicit_profile.resolve()))
    if repo_root is not None:
        candidates.append(("repo_root", (repo_root / ".nyssa-ai" / "agent-skills" / "writing-voice").resolve()))
    if user_home is not None:
        candidates.append(("user_home", (user_home / ".nyssa-ai" / "agent-skills" / "writing-voice").resolve()))

    for scope, bundle_dir in candidates:
        if not bundle_dir.exists():
            continue
        voice_md = bundle_dir / "VOICE.md"
        if not voice_md.is_file():
            return {
                "scope": scope,
                "bundle_dir": str(bundle_dir),
                "valid": False,
                "is_default_fallback": False,
                "diagnostic": f"Incomplete Writing Voice Profile bundle in {scope}: {bundle_dir} exists but lacks VOICE.md.",
            }
        style_md = bundle_dir / "STYLE.md"
        lint_rules = bundle_dir / "lint-rules.json"
        return {
            "scope": scope,
            "bundle_dir": str(bundle_dir),
            "voice_path": str(voice_md),
            "style_path": str(style_md) if style_md.is_file() else None,
            "lint_rules_path": str(lint_rules) if lint_rules.is_file() else str(DEFAULT_LINT_RULES_PATH),
            "valid": True,
            "is_default_fallback": False,
            "diagnostic": None,
        }

    voice_md = shipped_dir / "VOICE.md"
    style_md = shipped_dir / "STYLE.md"
    lint_rules = shipped_dir / "lint-rules.json"
    return {
        "scope": "default",
        "bundle_dir": str(shipped_dir),
        "voice_path": str(voice_md) if voice_md.is_file() else None,
        "style_path": str(style_md) if style_md.is_file() else None,
        "lint_rules_path": str(lint_rules) if lint_rules.is_file() else None,
        "valid": voice_md.is_file(),
        "is_default_fallback": True,
        "diagnostic": (
            "No personalized repo_root or user_home Writing Voice Profile found; using shipped default profile."
        ),
    }


def merge_rule_configs(base: dict[str, object], override: dict[str, object]) -> dict[str, object]:
    """Deep-merge an override lint rule dictionary onto a base configuration."""
    merged = deepcopy(base)
    override_rules = override.get("rules", override)
    if not isinstance(override_rules, dict):
        return merged
    raw_target = merged.get("rules")
    target_rules: dict[str, object] = dict(raw_target) if isinstance(raw_target, dict) else {}
    for key, val in override_rules.items():
        if key == "custom_patterns" and isinstance(val, list):
            target_rules["custom_patterns"] = deepcopy(val)
        elif isinstance(val, dict) and isinstance(target_rules.get(key), dict):
            existing = dict(target_rules[key])  # type: ignore[arg-type]
            existing.update(deepcopy(val))
            target_rules[key] = existing
        else:
            target_rules[key] = deepcopy(val)
    merged["rules"] = target_rules
    return merged


def _extract_config_payload(raw_data: dict[str, object]) -> dict[str, object] | None:
    if "rules" in raw_data and isinstance(raw_data["rules"], dict):
        return raw_data
    for nested_key in ("writingVoice", "writing_voice", "lint"):
        nested = raw_data.get(nested_key)
        if isinstance(nested, dict):
            if "rules" in nested and isinstance(nested["rules"], dict):
                return nested
            inner_lint = nested.get("lint")
            if isinstance(inner_lint, dict):
                return inner_lint
    return None


def load_lint_config(
    *,
    config_path: Path | None = None,
    repo_root: Path | None = None,
    user_home: Path | None = None,
    default_rules_path: Path | None = None,
) -> tuple[dict[str, object], list[str]]:
    """Load and layer deterministic style lint rules across default, user_home, and repo_root."""
    active = deepcopy(BUILTIN_DEFAULT_CONFIG)
    sources: list[str] = []

    shipped_path = default_rules_path or DEFAULT_LINT_RULES_PATH
    if shipped_path.is_file():
        loaded = json.loads(shipped_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            active = merge_rule_configs(active, loaded)
        sources.append(str(shipped_path))
    else:
        sources.append("builtin:default")

    candidate_files: list[Path] = []
    if user_home is not None:
        candidate_files.extend([
            user_home / ".nyssa-ai" / "agent-skills" / "config.json",
            user_home / ".nyssa-ai" / "agent-skills" / "writing-voice" / "lint-rules.json",
        ])
    if repo_root is not None:
        candidate_files.extend([
            repo_root / ".nyssa-ai" / "agent-skills" / "config.json",
            repo_root / ".nyssa-ai" / "agent-skills" / "writing-voice" / "lint-rules.json",
        ])
    if config_path is not None:
        candidate_files.append(config_path)

    for candidate in candidate_files:
        if not candidate.is_file():
            continue
        raw = json.loads(candidate.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            continue
        payload = _extract_config_payload(raw)
        if payload is not None:
            active = merge_rule_configs(active, payload)
            sources.append(str(candidate))

    return active, sources


def config(
    *,
    config_path: Path | None = None,
    repo_root: Path | None = None,
    user_home: Path | None = None,
    default_rules_path: Path | None = None,
) -> tuple[dict[str, object], list[str]]:
    """Primary export matching module filename config.py."""
    return load_lint_config(
        config_path=config_path,
        repo_root=repo_root,
        user_home=user_home,
        default_rules_path=default_rules_path,
    )
