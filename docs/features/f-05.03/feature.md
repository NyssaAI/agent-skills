---
id: F-05.03
group: "05"
status: completed
---

# F-05.03 Scaffold Scoped Writing Voice Profiles with Repository Privacy Guards

## Summary

Initialize and inspect `VOICE.md` profile directories with `.gitignore` privacy verification on repository scopes, structural section checks, and `.temp/` recovery snapshots before updates.

## User Need

Users creating or updating a personal (`user_home`) or repository (`repo_root`) `Writing Voice Profile` need deterministic guardrails so private writing samples never leak into public Git commits, `VOICE.md` always retains valid sections, and previous versions are backed up before edits.

## Conceptual Context

- [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../../concepts/c-01-three-scope-configuration-and-storage-boundaries.md): Verifies `.gitignore` privacy exclusions in Project (`repo_root`) and backs up prior profiles under `.temp/`.
- [C-06: Scoped Writing Voice Precedence & Deterministic Style Calibration](../../concepts/c-06-scoped-writing-voice-and-style-calibration.md): Initializes and inspects scoped `VOICE.md` profiles with `.gitignore` privacy checks and `.temp/` backups.

## Use Cases

None yet.

## Scope

- Extend `src/writing_voice/` and `skills/write-like-me/scripts/lint_style.py` with `init-profile`, `validate-profile`, and `check-privacy` subcommands targeting `user_home` or `repo_root` scopes (blocking `vault_root` and `plugin_root`).
- Before initializing or updating `<repo_root>/.nyssa-ai/agent-skills/writing-voice/` (including personal `examples/`), verify whether `.nyssa-ai/agent-skills/writing-voice/` is gitignored or tracked on purpose for a shared team voice, refusing unguarded private writes on public remotes unless `--shared-repo-profile` is confirmed.
- Validate that `VOICE.md` contains required structural headings (`Scope`, `Explicit preferences`, `Voice characteristics`, `Structure & Formatting`, `Context modes`, `Factual & Epistemic Hygiene`, `Evidence and confidence`) and zero retired `STYLE.md` sibling files.
- Snapshot existing `VOICE.md` and `lint-rules.json` files into `<active_root>/.temp/agent-skills/writing-voice/backups/<timestamp>/` prior to any profile update.

## Out of Scope

- Triggering unsolicited voice onboarding during unrelated coding or file-management requests.

## Inputs

- Target scope (`user_home` or `repo_root`), active root paths, and optional `--shared-repo-profile` confirmation flag.

## Outputs

- Scaffolded or validated `VOICE.md` and optional `lint-rules.json` at the authorized scope, `.gitignore` privacy status report, and timestamped `.temp/` backup path when updating an existing profile.

## Acceptance

- Attempting to scaffold a profile inside `vault_root` or `plugin_root` fails immediately with zero bytes written.
- Updating an existing `VOICE.md` writes a recoverable byte-identical backup under `.temp/agent-skills/writing-voice/backups/` before modifying the profile.
- `validate-profile` flags missing required `VOICE.md` headings or lingering retired `STYLE.md` files with actionable repair guidance.

## Dependencies

- `F-00.01`
- `F-05.01`
