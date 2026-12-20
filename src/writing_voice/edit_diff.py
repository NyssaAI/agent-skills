"""Responsibility: Extract candidate VOICE.md preferences and lint-rules.json bans from user-approved edit diffs.
Public interface:
+-- CandidateVoiceRule
+-- EditDiffReport
`-- extract_rules_from_edit_diff(original_text, edited_text)
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re

from writing_voice.lint_report import NON_ADVERB_LY_WORDS

_FM_RE = re.compile(r"\A---\r?\n.*?\r?\n---(?:\r?\n|\Z)", re.S)
_FENCE_RE = re.compile(r"^(?:`{3,}|~{3,}).*?^(?:`{3,}|~{3,})[ \t]*$", re.M | re.S)
_QUOTE_RE = re.compile(r"^[ \t]*>.*$", re.M)
_SOURCE_HEADER_RE = re.compile(r"^(?:Message-ID|UID|SEQUENCE|DTSTAMP|From|To|Sent|Subject):.*$", re.M | re.I)
_FACTUAL_TOKEN_RE = re.compile(
    r"^(?:\$?\d+(?:[.,:/\-]\d+)*|\d{4}[.\-/]\d{2}[.\-/]\d{2}|[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})$"
)
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'\-]{2,}")
_STOPWORDS = frozenset({
    "the", "and", "for", "that", "this", "with", "from", "have", "will", "your",
    "into", "about", "there", "their", "they", "were", "been", "being", "than",
    "then", "when", "where", "which", "while", "should", "would", "could", "our",
})


@dataclass(frozen=True)
class CandidateVoiceRule:
    """Proposed VOICE.md or lint-rules.json update backed by observed user edits."""

    rule_kind: str
    pattern_or_term: str
    rationale: str
    occurrences: int
    confidence: str


@dataclass(frozen=True)
class EditDiffReport:
    """Summary of candidate voice rules extracted from a draft-vs-edited comparison."""

    candidates: tuple[CandidateVoiceRule, ...]
    ignored_factual_edits: int
    staged_preview_path: str | None


def _clean_prose(raw: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = _FM_RE.sub("", text)
    text = _FENCE_RE.sub("", text)
    text = _QUOTE_RE.sub("", text)
    text = _SOURCE_HEADER_RE.sub("", text)
    return text


def extract_rules_from_edit_diff(
    original_text: str,
    edited_text: str,
    *,
    scratch_root: Path | None = None,
) -> EditDiffReport:
    """Compare original agent prose against user-approved edits to surface repeatable style rules."""
    orig_clean = _clean_prose(original_text)
    edit_clean = _clean_prose(edited_text)

    factual_tokens_before = Counter(t for t in orig_clean.split() if _FACTUAL_TOKEN_RE.match(t.strip(".,;:()")))
    factual_tokens_after = Counter(t for t in edit_clean.split() if _FACTUAL_TOKEN_RE.match(t.strip(".,;:()")))
    ignored_factual = sum((factual_tokens_before - factual_tokens_after).values())

    orig_words = Counter(w.lower() for w in _WORD_RE.findall(orig_clean) if w.lower() not in _STOPWORDS)
    edit_words = Counter(w.lower() for w in _WORD_RE.findall(edit_clean) if w.lower() not in _STOPWORDS)
    removed_counts = orig_words - edit_words

    candidates: list[CandidateVoiceRule] = []
    for word, removed_n in sorted(removed_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        if removed_n >= 2 and edit_words[word] == 0:
            candidates.append(
                CandidateVoiceRule(
                    rule_kind="banned_terms",
                    pattern_or_term=word,
                    rationale=f"Removed all {removed_n} occurrences of '{word}' across edited prose.",
                    occurrences=removed_n,
                    confidence="high" if removed_n >= 3 else "medium",
                )
            )

    orig_em = len(re.findall(r"\u2014|\u2015|(?<!-)-{2,3}(?!-)", orig_clean))
    edit_em = len(re.findall(r"\u2014|\u2015|(?<!-)-{2,3}(?!-)", edit_clean))
    if orig_em >= 2 and edit_em == 0:
        candidates.append(
            CandidateVoiceRule(
                rule_kind="em_dash",
                pattern_or_term="no-em-dash",
                rationale=f"Replaced all {orig_em} em-dashes with standard punctuation (parentheses, colons, commas).",
                occurrences=orig_em,
                confidence="high",
            )
        )

    non_adv = {w.lower() for w in NON_ADVERB_LY_WORDS}
    orig_adv = sum(1 for w in _WORD_RE.findall(orig_clean) if w.lower().endswith("ly") and len(w) >= 6 and w.lower() not in non_adv)
    edit_adv = sum(1 for w in _WORD_RE.findall(edit_clean) if w.lower().endswith("ly") and len(w) >= 6 and w.lower() not in non_adv)
    if orig_adv - edit_adv >= 2:
        candidates.append(
            CandidateVoiceRule(
                rule_kind="adverbs_per_paragraph",
                pattern_or_term="reduce-ly-adverbs",
                rationale=f"Cut {orig_adv - edit_adv} '-ly' adverbs from drafted prose.",
                occurrences=orig_adv - edit_adv,
                confidence="medium",
            )
        )

    staged_path: str | None = None
    if scratch_root is not None and candidates:
        out_dir = scratch_root.resolve() / ".temp" / "agent-skills" / "writing-voice"
        out_dir.mkdir(parents=True, exist_ok=True)
        preview = out_dir / "candidate-rules.json"
        payload = {
            "ignored_factual_edits": ignored_factual,
            "candidates": [asdict(c) for c in candidates],
        }
        preview.write_bytes((json.dumps(payload, indent=2) + "\n").encode("utf-8"))
        staged_path = str(preview)

    return EditDiffReport(
        candidates=tuple(candidates),
        ignored_factual_edits=ignored_factual,
        staged_preview_path=staged_path,
    )
