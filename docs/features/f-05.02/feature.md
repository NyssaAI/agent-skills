---
id: F-05.02
group: "05"
status: completed
---

# F-05.02 Enforce Deterministic Writing Style Rules Across Drafted Artifacts

## Summary

Check drafted human-readable prose against layered `lint-rules.json` constraints (banning em-dashes, contrast formulas, clichés, and excessive adverbs) while masking frontmatter, code, and quotes.

## User Need

Prompt instructions alone fail to stop LLMs from slipping em-dashes, `"it's like an X, but with Y"` analogies, and AI clichés into prose; users need a fast deterministic checker that catches every violation before a draft is delivered.

## Conceptual Context

- [C-06: Scoped Writing Voice Precedence & Deterministic Style Calibration](../../concepts/c-06-scoped-writing-voice-and-style-calibration.md): Runs layered `lint-rules.json` checks on drafted prose while masking frontmatter, code, and quotes.

## Use Cases

None yet.

## Scope

- Provide `src/writing_voice/linter.py` and bundled `skills/write-like-me/scripts/lint_style.py` (`lint` and `resolve-profile`) running on stock Python stdlib.
- Deep-merge `lint-rules.json` and `config.json` `writingVoice` rules across shipped defaults, `user_home`, `repo_root`, and optional `--config` overrides.
- Mask YAML frontmatter, fenced code blocks, inline backtick code spans, Markdown table delimiters, horizontal rules, and blockquoted passages before scanning prose.
- Enforce configured hard errors (`no-em-dash` including `--` substitutes, `no-like-x-but-with-y`, `banned-terms`, and custom error regexes) and configurable warnings (`max-adverbs-per-paragraph` ignoring non-adverb `-ly` words like `daily`, `only`, `early`, `family`).

## Out of Scope

- Linting raw source code files, JSON machine configs, or native `.eml` or `.ics` `Source Record` payloads.

## Inputs

- Draft Markdown or plain-text file (or stdin), `repo_root`, `user_home`, optional `--config` path, and optional `--fail-on-warnings` or `--json` flags.

## Outputs

- Structured `LintReport` JSON (or human-readable report) detailing `passed`, `error_count`, `warning_count`, active `config_sources`, and exact line/column/paragraph findings.

## Acceptance

- Prose containing Unicode em-dashes, ASCII `--` substitutes, `"it's like an X, but with Y"` phrasing, or banned terms (`load-bearing`, `delve`, `tapestry`) fails with exit code `1` and exact line/column offsets.
- Em-dashes or `--` flags appearing inside YAML frontmatter, fenced code blocks, inline code spans, or `>` blockquotes produce zero false-positive findings.
- Repository `lint-rules.json` overrides layer cleanly over `user_home` and shipped default rules.

## Dependencies

- `F-00.01`
- `F-05.01`
