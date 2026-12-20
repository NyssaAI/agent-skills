---
id: F-05.04
group: "05"
status: completed
---

# F-05.04 Extract Candidate Writing Voice Rules from Approved Edit Diffs

## Summary

Compare agent drafts against user-edited revisions (excluding verbatim quotes and `Source Record` payloads) to propose repeatable `VOICE.md` preferences and `lint-rules.json` patterns.

## User Need

When a user edits an agent-generated email or memo to sound right, they want those corrections distilled into concrete, reviewable `VOICE.md` rules and `lint-rules.json` bans without manually hand-authoring regular expressions or risking one-off factual edits polluting their voice profile.

## Conceptual Context

- [C-06: Scoped Writing Voice Precedence & Deterministic Style Calibration](../../concepts/c-06-scoped-writing-voice-and-style-calibration.md): Compares agent drafts with user-edited text to propose repeatable `VOICE.md` habits and `lint-rules.json` patterns.

## Use Cases

None yet.

## Scope

- Add a deterministic diff-analysis helper (`diff-edits`) in `src/writing_voice/` comparing an initial draft against the user's approved final text while stripping frontmatter, code blocks, blockquotes, and `Source Record` excerpts.
- Classify observed changes into candidate stylistic signals (repeated word or phrase removals, punctuation replacements, sentence-length compression, paragraph adverb reductions, and list-formatting shifts) versus task-specific factual edits (dates, names, numbers, commitments).
- Emit a structured JSON candidate report proposing specific `banned_terms`, `custom_patterns`, or `VOICE.md` preference bullets with source diff citations and confidence tags, staged under `.temp/agent-skills/writing-voice/` until approved by the user.
- Apply approved rule additions atomically via `F-05.03` backup guards without embedding confidential sample text into tracked files.

## Out of Scope

- Silently mutating `VOICE.md` or `lint-rules.json` without explicit user review and approval of proposed rules.

## Inputs

- Original draft path, user-edited revision path, and active `Writing Voice Profile` bundle.

## Outputs

- Structured candidate-rule report separating repeatable stylistic edits from factual changes, plus ready-to-apply `lint-rules.json` and `VOICE.md` patch previews in `.temp/`.

## Acceptance

- Changes limited to dates, prices, recipient names, or quoted `>` blocks produce zero candidate voice-rule mutations.
- Repeated removal of specific filler phrases or punctuation habits across edited paragraphs surfaces a cited candidate `banned_terms` or `VOICE.md` rule without modifying active profile files until approved.
- Zero raw confidential sample sentences are copied into `lint-rules.json` or shared repository profiles without user consent.

## Dependencies

- `F-05.01`
- `F-05.02`
- `F-05.03`
