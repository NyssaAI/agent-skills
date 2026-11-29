---
name: write-like-me
description: >-
  Use this skill when the user asks to "draft this email in my voice", "rewrite this message like me",
  "sound like me", "learn my writing style", "update my voice profile", "inspect my writing voice",
  or "lint this draft against my writing style rules".
  Covers personal writing style emulation, tone calibration, profile maintenance, and deterministic style linting.
  Do NOT use this skill for third-party house-style copy editing, typo/spelling fixes on publication copy, or general technical explanations, nor for filing notes or organizing vaults (use `para-vault`), Daily Tasks planning, check-ins, or task capture (use `daily-tasks`), or raw file operations (use `manage-file-operations`).
---

# Write Like Me

> [!IMPORTANT] Scope Directive
> Unified **Sibling Facade Skill** orchestrating runtime user **Writing Voice Profile** drafting (`workflows/draft.md`), profile calibration/maintenance (`workflows/maintain.md`), and deterministic style checking (`src/writing_voice/linter.py`). It does NOT own third-party house-style copy editing or general non-voice explanations.

---

## Triage Matrix & Bundled Reference Map

Match the user's intent to the target workflow and supporting references:

| User Intent / Request | Target Runbook | Execution Steps Summary | Supporting References & Assets |
| :--- | :--- | :--- | :--- |
| **Draft or rewrite in personal voice** | [`workflows/draft.md`](workflows/draft.md) | 1. Identify facts, audience, and destination format.<br>2. Resolve one atomic profile bundle (`explicit` $\rightarrow$ `repo_root` $\rightarrow$ `user_home` $\rightarrow$ shipped default).<br>3. Draft in the selected mode and run [`scripts/lint_style.py`](scripts/lint_style.py) (`src/writing_voice/linter.py`).<br>4. Disclose if the shipped default profile was used; leave profile files untouched. | [`references/drafting-and-review.md`](references/drafting-and-review.md)<br>[`references/storage.md`](references/storage.md)<br>[`scripts/lint_style.py`](scripts/lint_style.py)<br>[`assets/default-profile/VOICE.md`](assets/default-profile/VOICE.md)<br>[`assets/default-profile/STYLE.md`](assets/default-profile/STYLE.md)<br>[`assets/default-profile/lint-rules.json`](assets/default-profile/lint-rules.json) |
| **Setup, inspect, or calibrate voice profile** | [`workflows/maintain.md`](workflows/maintain.md) | 1. Resolve read/write scope (`repo_root` vs `user_home`) and verify `.gitignore` privacy exclusions.<br>2. Separate user-authored samples from quotes, AI drafts, and house style.<br>3. Extract habits with evidence/confidence or learn from approved edits.<br>4. Back up prior state in `.temp/agent-skills/writing-voice/` and persist approved rules. | [`references/calibration.md`](references/calibration.md)<br>[`references/learning-from-edits.md`](references/learning-from-edits.md)<br>[`references/profile-schema.md`](references/profile-schema.md)<br>[`references/storage.md`](references/storage.md) |

---

## Core Guidelines & Invariants

1. **Facts & Intent Preservation**: Emulating voice never authorizes changing supplied facts, commitments, constraints, or uncertainty levels.
2. **Drafting Reads; Maintenance Writes**: Ordinary drafting reads profile files and leaves their bytes unchanged. Profile updates occur only when explicitly requested or when draft corrections are approved for learning.
3. **Evidence-Backed Calibration & Shipped Default Fallback**: Base personal tone guidelines strictly on authentic user samples, never on agent hallucinations or third-party boilerplate. When neither `repo_root` nor `user_home` contains a custom `Writing Voice Profile`, fall back to the shipped read-only baseline bundle at [`assets/default-profile/`](assets/default-profile/VOICE.md) (`VOICE.md`, `STYLE.md`, and `lint-rules.json`) while disclosing that the shipped default profile was applied.
4. **Scope Precedence**: Follow `NyssaAI.Configuration` canonical `.nyssa-ai/` discovery across `user_home` (`~/.nyssa-ai/agent-skills/config.json`) and `repo_root` (`<repo_root>/.nyssa-ai/agent-skills/config.json`). For atomic `Writing Voice Profile` bundle selection, resolve in canonical order: explicit pointer $\rightarrow$ `repo_root` override (`<repo_root>/.nyssa-ai/agent-skills/writing-voice/`) $\rightarrow$ `user_home` fallback (`~/.nyssa-ai/agent-skills/writing-voice/`) $\rightarrow$ shipped default profile (`<plugin_root>/skills/write-like-me/assets/default-profile/`). Never probe retired `.nyssaai` or `.nyssa` directories automatically (accepted only when explicitly passed by the user for one-off migration), never read retired `NYSSA_PLUGIN_STATE_DIR`, and never store `.nyssa-ai/` inside `vault_root` or `plugin_root`.
5. **Deterministic Style Linting (`src/writing_voice/linter.py`)**: Run the deterministic style checker (`python "<plugin_root>/src/writing_voice/linter.py" lint <draft-path> --json`) against drafted prose to enforce configured hard errors (no em-dashes `—` / `--`, no formulaic `"it's like an X, but with Y"` phrasing, no banned clichés/terms like `load-bearing`) and configurable warnings (such as $>2$ `-ly` adverbs per paragraph), layered from [`assets/default-profile/lint-rules.json`](assets/default-profile/lint-rules.json) through `user_home` and `repo_root` `config.json` / `lint-rules.json`.

---

## Verification

Before reporting completion of any writing voice task:
- [ ] For drafting tasks, confirm facts and meaning match the source request, with personal tone (or the shipped default profile when no user profile exists) applied without altering commitments.
- [ ] Confirm the deterministic style checker (`src/writing_voice/linter.py`) passes with zero hard errors (and any configurable warnings resolved or disclosed) unless explicitly overridden by required destination house style.
- [ ] For profile updates, verify modified files are saved in the authorized `user_home` (`~/.nyssa-ai/agent-skills/writing-voice/`) or `repo_root` (`<repo_root>/.nyssa-ai/agent-skills/writing-voice/`) scope (never inside `vault_root` or `plugin_root`).
- [ ] Confirm no private scratch or confidential sample text leaks into persistent public outputs.
- [ ] Confirm `VOICE.md` and `STYLE.md` conform to the profile schema in [`references/profile-schema.md`](references/profile-schema.md).
