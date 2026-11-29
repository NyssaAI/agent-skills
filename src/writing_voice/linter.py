"""Responsibility: Deterministic writing-voice style checker and CLI for configurable hard errors and warnings.
Public interface:
+-- lint_file(file_path, config_path, repo_root, user_home, fail_on_warnings)
+-- lint_text(text, config, config_sources, fail_on_warnings)
+-- linter(argv)
+-- main(argv)
`-- report_to_dict(report)
"""

from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
import re
import sys

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from writing_voice.config import (  # noqa: E402
    load_lint_config,
    merge_rule_configs,
    resolve_profile_bundle,
)
from writing_voice.lint_finding import LintFinding  # noqa: E402
from writing_voice.lint_report import (  # noqa: E402
    BUILTIN_DEFAULT_CONFIG,
    DEFAULT_LINT_RULES_PATH,
    DEFAULT_PROFILE_DIR,
    LintReport,
    NON_ADVERB_LY_WORDS,
)

__all__ = [
    "DEFAULT_LINT_RULES_PATH",
    "DEFAULT_PROFILE_DIR",
    "LintFinding",
    "LintReport",
    "lint_file",
    "lint_text",
    "linter",
    "load_lint_config",
    "main",
    "report_to_dict",
    "resolve_profile_bundle",
]


def report_to_dict(report: LintReport) -> dict[str, object]:
    """Serialize a frozen LintReport into a JSON-compatible dictionary."""
    return {
        "passed": report.passed,
        "error_count": report.error_count,
        "warning_count": report.warning_count,
        "config_sources": list(report.config_sources),
        "findings": [asdict(item) for item in report.findings],
    }


def _mask_preserved_regions(text: str) -> str:
    chars = list(text)

    def _blank_span(start: int, end: int) -> None:
        for idx in range(start, end):
            if chars[idx] != "\n":
                chars[idx] = " "

    fm_match = re.match(r"\A---\r?\n.*?\r?\n---(?:\r?\n|\Z)", text, re.S)
    if fm_match:
        _blank_span(fm_match.start(), fm_match.end())

    for match in re.finditer(r"^(?:`{3,}|~{3,}).*?^(?:`{3,}|~{3,})[ \t]*$", text, re.M | re.S):
        _blank_span(match.start(), match.end())

    for match in re.finditer(r"^[ \t]*>.*$", text, re.M):
        _blank_span(match.start(), match.end())

    masked_so_far = "".join(chars)
    for match in re.finditer(r"`[^`\n]+`", masked_so_far):
        _blank_span(match.start(), match.end())

    return "".join(chars)


def _offset_to_line_col(text: str, offset: int) -> tuple[int, int]:
    line = text.count("\n", 0, offset) + 1
    last_nl = text.rfind("\n", 0, offset)
    col = offset + 1 if last_nl == -1 else offset - last_nl
    return line, col


def _split_paragraphs_with_offsets(masked_text: str) -> list[tuple[int, int, str]]:
    paragraphs: list[tuple[int, int, str]] = []
    pos = 0
    para_num = 0
    for match in re.finditer(r"(?:^|\n)[ \t]*\n+", masked_text):
        chunk = masked_text[pos:match.start()]
        if chunk.strip():
            first_non_ws = len(chunk) - len(chunk.lstrip())
            para_num += 1
            paragraphs.append((para_num, pos + first_non_ws, chunk.strip()))
        pos = match.end()
    tail = masked_text[pos:]
    if tail.strip():
        first_non_ws = len(tail) - len(tail.lstrip())
        para_num += 1
        paragraphs.append((para_num, pos + first_non_ws, tail.strip()))
    return paragraphs


def _paragraph_for_offset(paragraphs: list[tuple[int, int, str]], offset: int) -> int:
    current = 1
    for para_idx, start_offset, _ in paragraphs:
        if offset >= start_offset:
            current = para_idx
        else:
            break
    return current


def _check_pattern_rules(
    masked: str,
    rules: dict[str, object],
    paragraphs: list[tuple[int, int, str]],
) -> list[LintFinding]:
    findings: list[LintFinding] = []

    em_rule = rules.get("em_dash")
    if isinstance(em_rule, dict) and em_rule.get("enabled", True):
        rule_id = str(em_rule.get("id", "no-em-dash"))
        severity = str(em_rule.get("severity", "error")).lower()
        msg = str(em_rule.get("message", "Em-dash detected."))
        allow_double = bool(em_rule.get("allow_double_hyphen", False))
        pattern = r"\u2014|\u2015" if allow_double else r"\u2014|\u2015|(?<!-)-{2,3}(?!-)"
        for match in re.finditer(pattern, masked):
            nl_end = masked.find("\n", match.end())
            line_text = masked[masked.rfind("\n", 0, match.start()) + 1 : (nl_end if nl_end != -1 else len(masked))]
            if re.fullmatch(r"[ \t|:\-]+", line_text):
                continue
            line, col = _offset_to_line_col(masked, match.start())
            findings.append(LintFinding(rule_id, severity, line, col, _paragraph_for_offset(paragraphs, match.start()), match.group(0), msg))

    like_rule = rules.get("like_x_but_y")
    if isinstance(like_rule, dict) and like_rule.get("enabled", True):
        rule_id = str(like_rule.get("id", "no-like-x-but-with-y"))
        severity = str(like_rule.get("severity", "error")).lower()
        msg = str(like_rule.get("message", "Formulaic 'it's like an X, but with/for Y' phrasing detected."))
        raw_patterns = like_rule.get("patterns")
        patterns = [str(p) for p in raw_patterns] if isinstance(raw_patterns, list) and raw_patterns else [
            r"\b(?:(?:it['\u2019]s|it\s+is|that['\u2019]s|that\s+is|they['\u2019]re|they\s+are)\s+like|think\s+of\s+(?:it|this|them)\s+as)\s+(?:an?\s+|the\s+)?[^.?!;\n]{1,80}?\bbut\s+(?:with|for|without|instead)\b"
        ]
        for raw_pat in patterns:
            for match in re.finditer(raw_pat, masked, re.I):
                line, col = _offset_to_line_col(masked, match.start())
                findings.append(LintFinding(rule_id, severity, line, col, _paragraph_for_offset(paragraphs, match.start()), match.group(0).strip(), msg))

    banned_rule = rules.get("banned_terms")
    if isinstance(banned_rule, dict) and banned_rule.get("enabled", True):
        rule_id = str(banned_rule.get("id", "banned-terms"))
        severity = str(banned_rule.get("severity", "error")).lower()
        base_msg = str(banned_rule.get("message", "Banned cliché or AI-tell phrase detected."))
        raw_terms = banned_rule.get("terms")
        terms = [str(t).strip() for t in raw_terms if str(t).strip()] if isinstance(raw_terms, list) else []
        seen_spans: set[tuple[int, int]] = set()
        for term in sorted(terms, key=len, reverse=True):
            escaped = [re.escape(part) for part in re.split(r"[\s\-]+", term) if part]
            if not escaped:
                continue
            for match in re.finditer(r"\b" + r"[\s\-]+".join(escaped) + r"\b", masked, re.I):
                span = (match.start(), match.end())
                if any(not (span[1] <= s[0] or span[0] >= s[1]) for s in seen_spans):
                    continue
                seen_spans.add(span)
                line, col = _offset_to_line_col(masked, match.start())
                findings.append(LintFinding(rule_id, severity, line, col, _paragraph_for_offset(paragraphs, match.start()), match.group(0), f"{base_msg} ('{match.group(0)}')"))

    custom_patterns = rules.get("custom_patterns")
    if isinstance(custom_patterns, list):
        for idx, custom in enumerate(custom_patterns):
            if not isinstance(custom, dict) or not custom.get("enabled", True):
                continue
            raw_pat = custom.get("pattern")
            if not isinstance(raw_pat, str) or not raw_pat:
                continue
            rule_id = str(custom.get("id", f"custom-pattern-{idx + 1}"))
            severity = str(custom.get("severity", "warning")).lower()
            msg = str(custom.get("message", f"Custom style rule '{rule_id}' triggered."))
            flags = re.I if custom.get("ignore_case", True) else 0
            for match in re.finditer(raw_pat, masked, flags):
                line, col = _offset_to_line_col(masked, match.start())
                findings.append(LintFinding(rule_id, severity, line, col, _paragraph_for_offset(paragraphs, match.start()), match.group(0), msg))

    return findings


def lint_text(
    text: str,
    config: dict[str, object] | None = None,
    *,
    config_sources: list[str] | None = None,
    fail_on_warnings: bool = False,
) -> LintReport:
    """Run deterministic style checks on prose text and return a structured LintReport."""
    active_config = deepcopy(BUILTIN_DEFAULT_CONFIG)
    if config is not None:
        active_config = merge_rule_configs(active_config, config)
    raw_rules = active_config.get("rules")
    rules: dict[str, object] = raw_rules if isinstance(raw_rules, dict) else {}

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    masked = _mask_preserved_regions(normalized)
    paragraphs = _split_paragraphs_with_offsets(masked)
    findings = _check_pattern_rules(masked, rules, paragraphs)

    adverb_rule = rules.get("adverbs_per_paragraph")
    if isinstance(adverb_rule, dict) and adverb_rule.get("enabled", True):
        rule_id = str(adverb_rule.get("id", "max-adverbs-per-paragraph"))
        severity = str(adverb_rule.get("severity", "warning")).lower()
        raw_max = adverb_rule.get("max_per_paragraph", 2)
        max_allowed = int(raw_max) if isinstance(raw_max, (int, str)) else 2
        raw_ignore = adverb_rule.get("ignore_words")
        extra_ignore = {w.lower() for w in raw_ignore if isinstance(w, str)} if isinstance(raw_ignore, list) else set()
        ignore_words = extra_ignore | {w.lower() for w in NON_ADVERB_LY_WORDS}
        base_msg = str(adverb_rule.get("message", "Paragraph exceeds maximum allowed adverbs (-ly words)."))

        for para_idx, start_offset, para_text in paragraphs:
            adverbs = [
                m for m in re.finditer(r"\b[A-Za-z]{4,}ly\b", para_text)
                if m.group(0).lower() not in ignore_words
            ]
            if len(adverbs) > max_allowed:
                line, col = _offset_to_line_col(masked, start_offset + adverbs[max_allowed].start())
                matched_words = ", ".join(m.group(0) for m in adverbs)
                findings.append(
                    LintFinding(
                        rule_id=rule_id,
                        severity=severity,
                        line=line,
                        column=col,
                        paragraph=para_idx,
                        match=matched_words,
                        message=f"{base_msg} Found {len(adverbs)} adverbs in paragraph {para_idx} (max {max_allowed}): {matched_words}.",
                    )
                )

    findings.sort(key=lambda item: (item.line, item.column, 0 if item.severity == "error" else 1, item.rule_id))
    error_count = sum(1 for item in findings if item.severity == "error")
    warning_count = sum(1 for item in findings if item.severity == "warning")
    passed = error_count == 0 and (not fail_on_warnings or warning_count == 0)

    return LintReport(
        passed=passed,
        error_count=error_count,
        warning_count=warning_count,
        findings=tuple(findings),
        config_sources=tuple(config_sources or ()),
    )


def lint_file(
    file_path: Path,
    *,
    config_path: Path | None = None,
    repo_root: Path | None = None,
    user_home: Path | None = None,
    fail_on_warnings: bool = False,
) -> LintReport:
    """Lint a prose file on disk using layered configuration."""
    config, sources = load_lint_config(config_path=config_path, repo_root=repo_root, user_home=user_home)
    content = file_path.read_text(encoding="utf-8")
    return lint_text(content, config, config_sources=sources, fail_on_warnings=fail_on_warnings)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for lint and resolve-profile commands."""
    parser = argparse.ArgumentParser(description="Deterministic writing-voice style checker and profile resolver.")
    subparsers = parser.add_subparsers(dest="command")

    lint_p = subparsers.add_parser("lint", help="Lint one or more files (or '-' for stdin).")
    lint_p.add_argument("targets", nargs="+", help="File paths to lint, or '-' for stdin.")
    lint_p.add_argument("--config", type=Path, default=None, help="Explicit lint-rules.json or config.json path.")
    lint_p.add_argument("--repo-root", type=Path, default=None, help="Optional repo_root for layered config discovery.")
    lint_p.add_argument("--user-home", type=Path, default=None, help="Optional user_home for layered config discovery.")
    lint_p.add_argument("--fail-on-warnings", action="store_true", help="Exit non-zero on warnings as well as errors.")
    lint_p.add_argument("--json", action="store_true", help="Output structured JSON report.")

    res_p = subparsers.add_parser("resolve-profile", help="Resolve active Writing Voice Profile bundle.")
    res_p.add_argument("--explicit", type=Path, default=None, help="Explicit profile directory pointer.")
    res_p.add_argument("--repo-root", type=Path, default=None, help="Active repo_root path.")
    res_p.add_argument("--user-home", type=Path, default=None, help="User home directory (defaults to ~).")
    res_p.add_argument("--json", action="store_true", help="Output JSON.")

    raw_args = list(sys.argv[1:] if argv is None else argv)
    if raw_args and raw_args[0] not in {"lint", "resolve-profile", "-h", "--help"}:
        raw_args = ["lint", *raw_args]

    args = parser.parse_args(raw_args)
    if args.command == "resolve-profile":
        home = args.user_home if args.user_home is not None else Path.home()
        resolved = resolve_profile_bundle(explicit_profile=args.explicit, repo_root=args.repo_root, user_home=home)
        if args.json:
            print(json.dumps(resolved, indent=2))
        else:
            print(f"Scope: {resolved['scope']} (default_fallback={resolved['is_default_fallback']})\nBundle: {resolved['bundle_dir']}")
        return 0 if bool(resolved.get("valid")) else 1

    if args.command == "lint":
        config, sources = load_lint_config(config_path=args.config, repo_root=args.repo_root, user_home=args.user_home)
        results: dict[str, dict[str, object]] = {}
        overall_passed = True
        total_errors = 0
        total_warnings = 0

        for target in args.targets:
            text = sys.stdin.read() if target == "-" else Path(target).read_text(encoding="utf-8")
            label = "<stdin>" if target == "-" else str(Path(target))
            rep = lint_text(text, config, config_sources=sources, fail_on_warnings=args.fail_on_warnings)
            results[label] = report_to_dict(rep)
            total_errors += rep.error_count
            total_warnings += rep.warning_count
            overall_passed = overall_passed and rep.passed

        if args.json:
            payload: dict[str, object] = (
                next(iter(results.values()))
                if len(results) == 1
                else {"passed": overall_passed, "error_count": total_errors, "warning_count": total_warnings, "config_sources": sources, "files": results}
            )
            print(json.dumps(payload, indent=2))
        else:
            for label, rep_dict in results.items():
                print(f"[{'PASS' if rep_dict['passed'] else 'FAIL'}] {label} ({rep_dict['error_count']} errors, {rep_dict['warning_count']} warnings)")
        return 0 if overall_passed else 1

    parser.print_help()
    return 1


def linter(argv: list[str] | None = None) -> int:
    """Primary export matching module filename linter.py."""
    return main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
