"""Register the shared skills and startup foundation in Hermes Agent (harness-adapter)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
import re
from typing import Any


_HERE = Path(__file__).resolve().parent
PLUGIN_ROOT = _HERE if (_HERE / "skills").is_dir() else _HERE.parents[1]
SKILLS = PLUGIN_ROOT / "skills"
CORE = SKILLS / "manage-file-operations" / "references" / "foundation-file-management.md"
FILE_RULE = PLUGIN_ROOT / "rules" / "nyssa-baseline.md"
BEGIN = "<!-- agent-skills:file-management:begin -->"
END = "<!-- agent-skills:file-management:end -->"
VOICE = PLUGIN_ROOT / "rules" / "writing-voice.md"
VOICE_BEGIN = "<!-- agent-skills:writing-voice:begin -->"
VOICE_END = "<!-- agent-skills:writing-voice:end -->"
SKILL_HINT = (
    "Use skill_view to load the relevant agent-skills workflow: "
    "agent-package-manager, agent-telemetry, file-triage, manage-file-operations, manage-vault, or write-like-me."
)


def _strip_frontmatter(text: str) -> str:
    match = re.match(r"\A---\r?\n.*?\r?\n---\r?\n*", text, re.S)
    return text[match.end():].strip() if match else text.strip()


def _active_skill_hint() -> str:
    skills_dir = PLUGIN_ROOT / "skills"
    if not skills_dir.is_dir():
        return SKILL_HINT
    names = sorted(skill.parent.name for skill in skills_dir.glob("*/SKILL.md"))
    if not names:
        return ""
    if len(names) == 1:
        joined = names[0]
    elif len(names) == 2:
        joined = f"{names[0]} or {names[1]}"
    else:
        joined = ", ".join(names[:-1]) + f", or {names[-1]}"
    return f"Use skill_view to load the relevant agent-skills workflow: {joined}."


def foundation(session_info: Mapping[str, Any]) -> str:
    """Use the repo_root anchor when it already supplies the canonical core."""
    core_path = CORE if CORE.is_file() else (FILE_RULE if FILE_RULE.is_file() else None)
    core = _strip_frontmatter(core_path.read_text(encoding="utf-8")) if core_path is not None else ""
    voice = _strip_frontmatter(VOICE.read_text(encoding="utf-8")) if VOICE.is_file() else ""
    hint = _active_skill_hint()
    cwd_value = session_info.get("cwd") if isinstance(session_info, Mapping) else None
    if not cwd_value:
        return "\n\n".join(part for part in (core, voice, hint) if part)
    cwd = Path(str(cwd_value)).resolve()
    directories = (cwd, *cwd.parents)
    repo_root = next((directory for directory in directories if (directory / ".git").exists()), cwd)
    block = f"{BEGIN}\n{core}\n{END}" if core else ""
    voice_block = f"{VOICE_BEGIN}\n{voice}\n{VOICE_END}" if voice else ""
    core_supplied = False
    voice_supplied = False
    for directory in directories:
        anchor = directory / "AGENTS.md"
        if anchor.is_file():
            text = anchor.read_text(encoding="utf-8-sig")
            core_supplied = core_supplied or (bool(block) and block in text)
            voice_supplied = voice_supplied or (bool(voice_block) and voice_block in text)
        if directory == repo_root:
            break
    sections: list[str] = []
    if core:
        sections.append("The repository AGENTS.md supplies the file-management foundation." if core_supplied else core)
    if voice and not voice_supplied:
        sections.append(voice)
    if hint:
        sections.append(hint)
    return "\n\n".join(sections)


def register(ctx: Any) -> None:
    """Hermes Agent harness-adapter entry point."""
    for skill in sorted((PLUGIN_ROOT / "skills").glob("*/SKILL.md")):
        ctx.register_skill(skill.parent.name, skill)
    ctx.register_system_prompt_section(
        "nyssa.baseline",
        foundation,
        position="after_memory",
        max_chars=4000,
    )
