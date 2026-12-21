---
name: write-like-me
description: >-
  **ORCHESTRATOR SKILL** — Apply the user's `Writing Voice Profile` and deterministic style linting whenever writing or revising any human-readable artifact for a person to read, plus maintain `Writing Voice Profile` bundles.
  USE FOR: writing or revising any human-readable artifact (emails, messages, memos, reports, briefs, posts, summaries, proposals, or prose for a person to read), "draft this email in my voice", "rewrite this message like me", "sound like me", "learn my writing style", "update my voice profile", "inspect my writing voice", "lint this draft against my writing style rules".
  INVOKES: scripts/lint_style.py.
  DO NOT USE FOR: third-party house-style copy editing, typo/spelling-only fixes on publication copy, raw source code or machine schemas, filing notes or organizing vaults (use `manage-vault`), Daily Tasks planning, check-ins, or task capture (use `daily-tasks`), or raw file operations (use `manage-file-operations`).
---

# Write Like Me

> [!IMPORTANT] Scope Directive
> Unified **Sibling Facade Skill** invoked **any time the agent is writing or revising a human-readable artifact for a person to read** (emails, messages, memos, reports, briefs, posts, summaries, proposals, or other prose), orchestrating runtime drafting (`references/workflow-draft.md`), `Writing Voice Profile` calibration/maintenance (`references/workflow-maintain.md`), and deterministic style checking (`scripts/lint_style.py`). It does NOT own third-party house-style copy editing, raw source code/machine schemas, or verbatim quotes/`Source Record` payloads.

---

## Triage Matrix & Bundled Reference Map

Match the user's intent to the target workflow and supporting references:

| User Intent / Request | Target Runbook | Execution Steps Summary | Supporting References & Assets |
| :--- | :--- | :--- | :--- |
| **Write or revise any human-readable artifact** | [`references/workflow-draft.md`](references/workflow-draft.md) | 1. Identify facts, audience, and destination format.<br>2. Resolve one atomic profile bundle (`explicit` $\rightarrow$ `repo_root` $\rightarrow$ `user_home` $\rightarrow$ shipped default).<br>3. Draft in the selected mode and run [`scripts/lint_style.py`](scripts/lint_style.py).<br>4. Disclose if the shipped default profile was used; leave profile files untouched. | [`references/guide-drafting-and-review.md`](references/guide-drafting-and-review.md)<br>[`references/rule-storage.md`](references/rule-storage.md)<br>[`scripts/lint_style.py`](scripts/lint_style.py)<br>[`assets/default-profile/VOICE.md`](assets/default-profile/VOICE.md)<br>[`assets/default-profile/lint-rules.json`](assets/default-profile/lint-rules.json) |
| **Setup, inspect, or calibrate voice profile** | [`references/workflow-maintain.md`](references/workflow-maintain.md) | 1. Resolve read/write scope (`repo_root` vs `user_home`) and verify `.gitignore` privacy exclusions.<br>2. Separate user-authored samples from quotes, AI drafts, and house style.<br>3. Extract habits with evidence/confidence or learn from approved edits.<br>4. Back up prior state in `.temp/agent-skills/writing-voice/` and persist approved rules. | [`references/guide-calibration.md`](references/guide-calibration.md)<br>[`references/guide-learning-from-edits.md`](references/guide-learning-from-edits.md)<br>[`references/guide-profile-schema.md`](references/guide-profile-schema.md)<br>[`references/rule-storage.md`](references/rule-storage.md) |

---

## Core Guidelines & Invariants

1. **Facts & Intent Preservation**: Emulating voice never authorizes changing supplied facts, commitments, constraints, or uncertainty levels.
2. **Drafting Reads; Maintenance Writes**: Ordinary drafting reads profile files and leaves their bytes unchanged. Profile updates occur only when explicitly requested or when draft corrections are approved for learning.
3. **Evidence-Backed Calibration & Shipped Default Fallback**: Base personal tone guidelines strictly on authentic user samples, never on agent hallucinations or third-party boilerplate. When neither `repo_root` nor `user_home` contains a custom `Writing Voice Profile`, fall back to the shipped read-only baseline bundle at [`assets/default-profile/`](assets/default-profile/VOICE.md) (`VOICE.md` and `lint-rules.json`) while disclosing that the shipped default profile was applied.
4. **Scope Precedence (`Global` & `Project`)**: Follow `NyssaAI.Configuration` canonical `.nyssa-ai/` discovery across **Global** (`user_home`: `~/.nyssa-ai/agent-skills/config.json`) and **Project** (`repo_root`: `<repo_root>/.nyssa-ai/agent-skills/config.json`). For atomic `Writing Voice Profile` bundle selection, resolve in canonical order: explicit pointer $\rightarrow$ Project override (`<repo_root>/.nyssa-ai/agent-skills/writing-voice/`) $\rightarrow$ Global default (`~/.nyssa-ai/agent-skills/writing-voice/`) $\rightarrow$ shipped default profile (`<skill-dir>/assets/default-profile/`). Never probe retired `.nyssaai` or `.nyssa` directories automatically (accepted only when explicitly passed by the user for one-off migration), never read retired `NYSSA_PLUGIN_STATE_DIR`, and never store `.nyssa-ai/` inside `vault_root` or `plugin_root`.
5. **Deterministic Style Linting (`scripts/lint_style.py`)**: Run the bundled deterministic style checker (`python "<skill-dir>/scripts/lint_style.py" lint <draft-path> --json`) against drafted prose to enforce configured hard errors (no em-dashes `—` / `--`, no formulaic `"it's like an X, but with Y"` phrasing, no banned clichés/terms like `load-bearing`) and configurable warnings (such as $>2$ `-ly` adverbs per paragraph), layered from [`assets/default-profile/lint-rules.json`](assets/default-profile/lint-rules.json) through `user_home` and `repo_root` `config.json` / `lint-rules.json`.

---

## Verification

Before reporting completion of any writing voice task:
- [ ] For drafting tasks, confirm facts and meaning match the source request, with personal tone (or the shipped default profile when no user profile exists) applied without altering commitments.
- [ ] Confirm the bundled deterministic style checker (`scripts/lint_style.py`) passes with zero hard errors (and any configurable warnings resolved or disclosed) unless explicitly overridden by required destination house style.
- [ ] For profile updates, verify modified files are saved in the authorized `user_home` (`~/.nyssa-ai/agent-skills/writing-voice/`) or `repo_root` (`<repo_root>/.nyssa-ai/agent-skills/writing-voice/`) scope (never inside `vault_root` or `plugin_root`).
- [ ] Confirm no private scratch or confidential sample text leaks into persistent public outputs.
- [ ] Confirm `VOICE.md` conforms to the unified profile schema in [`references/guide-profile-schema.md`](references/guide-profile-schema.md).
