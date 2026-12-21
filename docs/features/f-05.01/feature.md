---
id: F-05.01
group: "05"
status: completed
---

# F-05.01 Resolve Scoped Writing Voice Profiles with Shipped Baseline Fallback

## Summary

Select one atomic `Writing Voice Profile` directory across explicit task pointers, `repo_root` overrides, `user_home` defaults, and the read-only shipped baseline without cross-scope file blending.

## User Need

Writers working across personal projects and team repositories need repository-specific voice profiles to override their personal profile cleanly, personal profiles to apply everywhere else, and a clean baseline fallback when no custom profile exists yet.

## Conceptual Context

- [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../../concepts/c-01-three-scope-configuration-and-storage-boundaries.md): Resolves `Writing Voice Profile` directories across Project (`repo_root`), Global (`user_home`), and read-only `plugin_root` defaults.
- [C-06: Scoped Writing Voice Precedence & Deterministic Style Calibration](../../concepts/c-06-scoped-writing-voice-and-style-calibration.md): Selects one atomic `Writing Voice Profile` across explicit, `repo_root`, `user_home`, and shipped default scopes.

## Use Cases

None yet.

## Scope

- Resolve one atomic `Writing Voice Profile` directory in strict precedence order: explicit task pointer, `<repo_root>/.nyssa-ai/agent-skills/writing-voice/`, `~/.nyssa-ai/agent-skills/writing-voice/`, and shipped `<plugin_root>/skills/write-like-me/assets/default-profile/`.
- Require `VOICE.md` inside any custom profile directory and surface an explicit diagnostic on incomplete directories rather than merging `VOICE.md` or `examples/` across scopes.
- Disclose whenever the shipped default baseline profile is applied instead of claiming a calibrated personal match, and leave profile files untouched during drafting runs.
- Preserve facts, commitments, uncertainty qualifiers, quotes, and `Source Record` payloads verbatim regardless of active voice scope.

## Out of Scope

- Mutating `VOICE.md` during ordinary drafting tasks (profile scaffolding and learning belong to `F-05.03` and `F-05.04`).

## Inputs

- Optional explicit profile path, active `repo_root`, `user_home`, and shipped default profile directory.

## Outputs

- Resolved profile metadata (`scope`, `bundle_dir`, `voice_path`, `lint_rules_path`, `valid`, `is_default_fallback`, and `diagnostic`) exposed via `src/writing_voice/config.py` and `lint_style.py resolve-profile`.

## Acceptance

- When both `repo_root` and `user_home` profiles exist, `resolve-profile` selects `repo_root` atomically without reading `examples/` from `user_home`.
- When an explicit or `repo_root` `writing-voice/` directory exists without `VOICE.md`, resolution returns `valid: false` with an explicit diagnostic rather than silently falling back.
- When neither custom scope exists, resolution selects the shipped default `VOICE.md` with `is_default_fallback: true`.

## Dependencies

- `F-00.01`
