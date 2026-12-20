"""Responsibility: Scaffold, validate, and back up scoped Writing Voice Profile directories with .gitignore privacy guards.
Public interface:
+-- ProfileLifecycleReport
+-- check_repository_privacy(repo_root)
+-- scaffold_voice_profile()
`-- validate_voice_profile(profile_dir)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
import subprocess

from writing_voice.lint_report import DEFAULT_LINT_RULES_PATH, DEFAULT_PROFILE_DIR

REQUIRED_VOICE_SECTIONS: tuple[str, ...] = (
    "Scope",
    "Explicit preferences",
    "Voice characteristics",
    "Structure & Formatting",
    "Context modes",
    "Factual & Epistemic Hygiene",
    "Evidence and confidence",
)


@dataclass(frozen=True)
class ProfileLifecycleReport:
    """Result of scaffolding, validating, or privacy-checking a Writing Voice Profile."""

    passed: bool
    scope: str
    profile_dir: str
    privacy_guarded: bool
    backup_dir: str | None
    findings: tuple[str, ...] = ()


def check_repository_privacy(repo_root: Path) -> tuple[bool, str]:
    """Verify whether .nyssa-ai/agent-skills/writing-voice/ is excluded by .gitignore."""
    resolved = repo_root.resolve()
    gitignore = resolved / ".gitignore"
    if gitignore.is_file():
        for raw_line in gitignore.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip().rstrip("/")
            if not line or line.startswith("#") or line.startswith("!"):
                continue
            norm = line.lstrip("/")
            if norm in {
                ".nyssa-ai",
                ".nyssa-ai/*",
                ".nyssa-ai/agent-skills",
                ".nyssa-ai/agent-skills/writing-voice",
            }:
                return True, f"Excluded via .gitignore entry '{raw_line.strip()}'."

    if (resolved / ".git").exists():
        probe_target = ".nyssa-ai/agent-skills/writing-voice/VOICE.md"
        res = subprocess.run(
            ["git", "check-ignore", "-q", probe_target],
            cwd=resolved,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if res.returncode == 0:
            return True, "Excluded by Git ignore configuration."

    return False, "Path '.nyssa-ai/agent-skills/writing-voice/' is not ignored in .gitignore."


def validate_voice_profile(profile_dir: Path) -> ProfileLifecycleReport:
    """Check VOICE.md presence, required structural headings, and absence of retired STYLE.md."""
    resolved = profile_dir.resolve()
    findings: list[str] = []
    voice_md = resolved / "VOICE.md"
    if not voice_md.is_file():
        findings.append(f"Missing mandatory VOICE.md inside '{resolved}'.")
    else:
        content = voice_md.read_text(encoding="utf-8", errors="ignore")
        for heading in REQUIRED_VOICE_SECTIONS:
            pat = re.compile(rf"^##\s+{re.escape(heading)}\b", re.M | re.I)
            if not pat.search(content):
                findings.append(f"VOICE.md is missing required section '## {heading}'.")

    if (resolved / "STYLE.md").exists():
        findings.append("Retired STYLE.md detected; consolidate rules into VOICE.md and remove STYLE.md.")

    return ProfileLifecycleReport(
        passed=not findings,
        scope="validated",
        profile_dir=str(resolved),
        privacy_guarded=True,
        backup_dir=None,
        findings=tuple(findings),
    )


def _default_voice_template(scope_label: str) -> str:
    shipped = DEFAULT_PROFILE_DIR / "VOICE.md"
    if shipped.is_file():
        raw = shipped.read_text(encoding="utf-8")
        return re.sub(r"\A---\r?\n.*?\r?\n---\r?\n*", "", raw, flags=re.S)
    sections = "\n\n".join(f"## {sec}\n- Configured for {scope_label}." for sec in REQUIRED_VOICE_SECTIONS)
    return f"# Writing Voice Profile ({scope_label})\n\n{sections}\n"


def scaffold_voice_profile(
    *,
    scope: str,
    user_home: Path | None = None,
    repo_root: Path | None = None,
    vault_root: Path | None = None,
    plugin_root: Path | None = None,
    shared_repo_profile: bool = False,
    overwrite: bool = False,
    custom_voice_markdown: str | None = None,
) -> ProfileLifecycleReport:
    """Create or update a Writing Voice Profile in user_home or repo_root with privacy and backup guards."""
    clean_scope = scope.strip().lower()
    if clean_scope in {"vault_root", "vault"}:
        return ProfileLifecycleReport(
            passed=False,
            scope=clean_scope,
            profile_dir=str(vault_root or ""),
            privacy_guarded=False,
            backup_dir=None,
            findings=("Refusing to write Writing Voice Profile inside vault_root (zero .nyssa-ai/ allowed in vaults).",),
        )
    if clean_scope in {"plugin_root", "plugin"}:
        return ProfileLifecycleReport(
            passed=False,
            scope=clean_scope,
            profile_dir=str(plugin_root or ""),
            privacy_guarded=False,
            backup_dir=None,
            findings=("Refusing to write Writing Voice Profile inside read-only plugin_root.",),
        )

    if clean_scope == "repo_root":
        if repo_root is None:
            return ProfileLifecycleReport(False, clean_scope, "", False, None, ("repo_root is required for repo_root scope.",))
        active_base = repo_root.resolve()
        guarded, reason = check_repository_privacy(active_base)
        if not guarded and not shared_repo_profile:
            return ProfileLifecycleReport(
                passed=False,
                scope="repo_root",
                profile_dir=str(active_base / ".nyssa-ai" / "agent-skills" / "writing-voice"),
                privacy_guarded=False,
                backup_dir=None,
                findings=(
                    f"{reason} Add '.nyssa-ai/agent-skills/writing-voice/' to .gitignore or pass --shared-repo-profile.",
                ),
            )
        privacy_ok = guarded or shared_repo_profile
    elif clean_scope == "user_home":
        active_base = (user_home or Path.home()).resolve()
        privacy_ok = True
    else:
        return ProfileLifecycleReport(False, clean_scope, "", False, None, (f"Unsupported scope '{scope}'.",))

    target_dir = active_base / ".nyssa-ai" / "agent-skills" / "writing-voice"
    voice_path = target_dir / "VOICE.md"
    rules_path = target_dir / "lint-rules.json"
    backup_location: str | None = None

    if voice_path.is_file():
        if not overwrite:
            checked = validate_voice_profile(target_dir)
            return ProfileLifecycleReport(
                passed=checked.passed,
                scope=clean_scope,
                profile_dir=str(target_dir),
                privacy_guarded=privacy_ok,
                backup_dir=None,
                findings=checked.findings,
            )
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        b_dir = active_base / ".temp" / "agent-skills" / "writing-voice" / "backups" / stamp
        b_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(voice_path, b_dir / "VOICE.md")
        if rules_path.is_file():
            shutil.copy2(rules_path, b_dir / "lint-rules.json")
        backup_location = str(b_dir)

    target_dir.mkdir(parents=True, exist_ok=True)
    body = custom_voice_markdown if custom_voice_markdown is not None else _default_voice_template(clean_scope)
    voice_path.write_bytes(body.encode("utf-8"))
    if not rules_path.is_file() and DEFAULT_LINT_RULES_PATH.is_file():
        shutil.copy2(DEFAULT_LINT_RULES_PATH, rules_path)

    validated = validate_voice_profile(target_dir)
    return ProfileLifecycleReport(
        passed=validated.passed,
        scope=clean_scope,
        profile_dir=str(target_dir),
        privacy_guarded=privacy_ok,
        backup_dir=backup_location,
        findings=validated.findings,
    )
