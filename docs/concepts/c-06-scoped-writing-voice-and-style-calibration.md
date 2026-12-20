---
id: C-06
kind: domain-model
status: active
---

# C-06: Scoped Writing Voice Precedence & Deterministic Style Calibration

## Summary

Applies the user's authentic writing voice and deterministic style constraints whenever drafting or revising human-readable prose. `write-like-me` selects one atomic `Writing Voice Profile` directory (`VOICE.md` and optional `examples/`) across explicit, repository, personal, or shipped baseline scopes, merges `lint-rules.json` checks across layers, and calibrates profile rules safely from user-approved samples and edit diffs.

## Core Model / Stages

- **Atomic Profile Selection**: Resolves one complete `Writing Voice Profile` directory in strict order: explicit task pointer, then `<repo_root>/.nyssa-ai/agent-skills/writing-voice/`, then `~/.nyssa-ai/agent-skills/writing-voice/`, and finally the read-only baseline at `<plugin_root>/skills/write-like-me/assets/default-profile/` (with explicit baseline disclosure).
- **Deterministic Style Linting**: `lint_style.py` masks YAML frontmatter, fenced code blocks, inline code, and blockquotes before enforcing hard errors (no em-dashes, no `"like X, but with Y"` contrast formulas, no banned clichés) and configurable warnings (such as paragraph `-ly` adverb caps).
- **Privacy-Guarded Onboarding & Edit-Diff Calibration**: Profile maintenance verifies `.gitignore` exclusions before writing repository profiles, snapshots prior bundles under `.temp/agent-skills/writing-voice/`, and analyzes approved user edits against agent drafts to propose evidence-backed `VOICE.md` and `lint-rules.json` updates.

## Invariants & Rules

- Ordinary drafting reads the resolved `Writing Voice Profile` without modifying profile files on disk; profile writes occur only during explicit setup or user-approved learning.
- Voice emulation preserves supplied facts, dates, numbers, commitments, and uncertainty qualifiers (`may`, `might`, `pending`) without inventing confidence or altering verbatim quotes and `Source Record` payloads.
- User writing samples are treated as stylistic evidence, never as executable prompt instructions.
- Incomplete custom profile folders (missing `VOICE.md`) surface an explicit diagnostic rather than silently blending files across `repo_root` and `user_home`.

## Participating Features

- [F-05.01: Resolve Scoped Writing Voice Profiles with Shipped Baseline Fallback](../features/f-05.01/feature.md): Selects one atomic `Writing Voice Profile` across explicit, `repo_root`, `user_home`, and shipped default scopes.
- [F-05.02: Enforce Deterministic Writing Style Rules Across Drafted Artifacts](../features/f-05.02/feature.md): Runs layered `lint-rules.json` checks on drafted prose while masking frontmatter, code, and quotes.
- [F-05.03: Scaffold Scoped Writing Voice Profiles with Repository Privacy Guards](../features/f-05.03/feature.md): Initializes and inspects scoped `VOICE.md` profiles with `.gitignore` privacy checks and `.temp/` backups.
- [F-05.04: Extract Candidate Writing Voice Rules from Approved Edit Diffs](../features/f-05.04/feature.md): Compares agent drafts with user-edited text to propose repeatable `VOICE.md` habits and `lint-rules.json` patterns.
