"""Responsibility: Immutable aggregated report and default rule constants for writing-voice style linting.
Public interface:
+-- BUILTIN_DEFAULT_CONFIG
+-- DEFAULT_LINT_RULES_PATH
+-- DEFAULT_PROFILE_DIR
+-- LintReport
|   +-- config_sources
|   +-- error_count
|   +-- findings
|   +-- passed
|   `-- warning_count
+-- NON_ADVERB_LY_WORDS
`-- PLUGIN_ROOT
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from writing_voice.lint_finding import LintFinding

PLUGIN_ROOT = next(
    (
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "skills" / "write-like-me" / "assets" / "default-profile" / "lint-rules.json").is_file()
    ),
    Path(__file__).resolve().parents[2],
)
DEFAULT_PROFILE_DIR = PLUGIN_ROOT / "skills" / "write-like-me" / "assets" / "default-profile"
DEFAULT_LINT_RULES_PATH = DEFAULT_PROFILE_DIR / "lint-rules.json"

NON_ADVERB_LY_WORDS: frozenset[str] = frozenset({
    "ally", "anomaly", "apply", "assembly", "belly", "billy", "bully", "butterfly",
    "catalyst", "chilly", "comply", "costly", "curly", "daily", "deadly", "doily",
    "dragonfly", "early", "elderly", "family", "firefly", "fly", "folly", "friendly",
    "gargoyle", "ghostly", "gully", "hillbilly", "holly", "holy", "homely", "homily",
    "hourly", "illy", "imply", "italy", "jelly", "jolly", "july", "likely", "lily",
    "lively", "lonely", "lovely", "lowly", "manly", "melancholy", "monopoly",
    "monthly", "multiply", "nightly", "oily", "only", "orderly", "panoply", "parsley",
    "ply", "poly", "potbelly", "quarterly", "rally", "rely", "reply", "sally",
    "scholarly", "silly", "sly", "supply", "surly", "tally", "timely", "trolley",
    "ugly", "unlikely", "valley", "volley", "weekly", "worldly", "yearly",
})

BUILTIN_DEFAULT_CONFIG: dict[str, object] = {
    "schema": 1,
    "description": "Default deterministic writing-voice style lint rules (hard errors and configurable warnings).",
    "rules": {
        "em_dash": {
            "id": "no-em-dash",
            "enabled": True,
            "severity": "error",
            "allow_double_hyphen": False,
            "message": "Em-dash detected. Replace em-dashes with commas, parentheses, colons, or separate sentences.",
        },
        "like_x_but_y": {
            "id": "no-like-x-but-with-y",
            "enabled": True,
            "severity": "error",
            "patterns": [
                r"\b(?:(?:it['\u2019]s|it\s+is|that['\u2019]s|that\s+is|they['\u2019]re|they\s+are)\s+like|think\s+of\s+(?:it|this|them)\s+as)\s+(?:an?\s+|the\s+)?[^.?!;\n]{1,80}?\bbut\s+(?:with|for|without|instead)\b"
            ],
            "message": "Formulaic 'it's like an X, but with/for Y' phrasing detected. Describe the subject directly.",
        },
        "banned_terms": {
            "id": "banned-terms",
            "enabled": True,
            "severity": "error",
            "terms": [
                "load-bearing",
                "load bearing",
                "delve",
                "delves",
                "delving",
                "tapestry",
                "testament to",
                "underscores",
                "underscoring",
            ],
            "message": "Banned cliché or AI-tell phrase detected.",
        },
        "custom_patterns": [],
        "adverbs_per_paragraph": {
            "id": "max-adverbs-per-paragraph",
            "enabled": True,
            "severity": "warning",
            "max_per_paragraph": 2,
            "ignore_words": sorted(w.lower() for w in NON_ADVERB_LY_WORDS),
            "message": "Paragraph exceeds maximum allowed adverbs (-ly words).",
        },
    },
}


@dataclass(frozen=True)
class LintReport:
    """Aggregated lint report across a document or text snippet."""

    passed: bool
    error_count: int
    warning_count: int
    findings: tuple[LintFinding, ...] = ()
    config_sources: tuple[str, ...] = ()
