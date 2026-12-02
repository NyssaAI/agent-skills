# Drafting and Review

> [!IMPORTANT] Scope Directive
> This reference defines drafting rules, meaning preservation standards, mode selection, and review criteria when drafting in the user's authentic voice. It does NOT define storage paths (owned by `storage.md`) or profile schema definitions (owned by `profile-schema.md`).

## Apply the right guidance

Use the selected atomic explicit, `repo_root`, or `user_home` `Writing Voice Profile` bundle, resolved through [storage](rule-storage.md). Follow current explicit directions and required format or destination standards first. Apply approved explicit preferences and the relevant context mode, then supported inferred habits. Read relevant examples on demand rather than copying every example into the task.

An email may need an opening, context, and a clear request; chat may convey the same facts in one paragraph. Choose the mode supported by the profile and task. Avoid caricature: repeating a signature phrase or forcing every sentence to match one sample does not establish resemblance.

House-style-governed output uses the required house style. Apply compatible personal habits only where appropriate. Do not rewrite quoted passages, `Source Record` exports (email/calendar evidence), or third-party material into the user's voice unless the task specifically calls for a transformed version; preserve source identity and attribution.

If no personalized `repo_root` or `user_home` profile is present, apply the shipped read-only default profile ([`../assets/default-profile/VOICE.md`](../assets/default-profile/VOICE.md), [`../assets/default-profile/STYLE.md`](../assets/default-profile/STYLE.md), and [`../assets/default-profile/lint-rules.json`](../assets/default-profile/lint-rules.json)) together with explicit task instructions and any samples authorized for this task. Briefly explain that a personalized saved profile was unavailable (so the shipped baseline was used) and offer setup without requiring it. Do not create `.nyssa-ai/` profile directories, save inferred rules, or claim the draft matches calibrated personal preferences.

## Deterministic style checking (`src/writing_voice/linter.py`)

Run the deterministic checker on drafted text or files before finalizing:

```bash
python "<plugin_root>/src/writing_voice/linter.py" lint <draft-file> --json
```

By default (configured in [`../assets/default-profile/lint-rules.json`](../assets/default-profile/lint-rules.json) and overridable in `.nyssa-ai/agent-skills/config.json` or `.nyssa-ai/agent-skills/writing-voice/lint-rules.json`), the checker enforces:
- **Hard Errors (`severity: "error"`)**:
  - `no-em-dash`: Rejects em-dashes (`—`, `\u2014`) and double/triple-hyphen em-dash substitutes (`--`, `---`) in prose.
  - `no-like-x-but-with-y`: Rejects formulaic analogy phrasing such as `"It's like an X, but with/for Y"`.
  - `banned-terms`: Rejects configured banned terms and AI tells (including `load-bearing` / `load bearing`, `delve`, `tapestry`, `testament to`, `underscores`).
- **Configurable Warnings (`severity: "warning"`)**:
  - `max-adverbs-per-paragraph`: Warns when any paragraph contains more than `max_per_paragraph` (default `2`) `-ly` adverbs.
  - `custom_patterns`: User- or repo-configured regex patterns with configurable `"error"` or `"warning"` severity.

Fix all hard errors and revise paragraphs that trigger warnings unless a required destination house style or verbatim quote mandates the flagged text.

## Preserve meaning

Before polishing, identify the factual constraints: names, dates, amounts, events, causal claims, evidence, requested actions, commitments, intent, and degree of certainty. Compare the draft against them afterward. Do not add unsupported enthusiasm, agreement, promises, beliefs, facts, or intimacy merely to sound like the user. Preserve uncertainty such as “may” versus “will.” If a needed fact is missing, use an explicit placeholder or ask for it when necessary; never invent it.

For a rewrite, retain substantive content unless the user authorized changing it. Compression may remove repetition but must not erase a qualification or change the requested action. Resolve incompatible constraints honestly; voice guidance cannot override the task's factual meaning.

## Final check

- Meaning: are facts, commitments, intent, and uncertainty preserved?
- Voice: does the draft follow the applicable mode, explicit preferences, and supported patterns without exaggeration?
- Destination: does it meet the requested audience, format, evidence, and editorial requirements?
- Evidence: does comparison with an approved relevant example support the claimed resemblance? Qualify absent or sparse evidence.
- Boundary: did profile files remain unchanged, with no automatic learning, sample retention, or sending/publishing?

Deliver the text with only the explanation useful to the user. Requested draft corrections stay task-local unless the user authorizes [profile maintenance](workflow-maintain.md).
