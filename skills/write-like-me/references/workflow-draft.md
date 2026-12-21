# Workflow: Draft in User Voice

> [!IMPORTANT] Scope Directive
> This workflow handles writing, drafting, rewriting, and replying for any human-readable artifact meant for a person to read (emails, messages, memos, reports, briefs, posts, summaries, or prose) using resolved `Writing Voice Profile` bundles. It does NOT own modifying, calibrating, or creating `Writing Voice Profile` bundles (owned by `workflow-maintain.md`), filing drafted notes into `vault_root` (owned by `manage-vault`), or capturing/checking in on structured tasks and daily plans (owned by `daily-tasks`).

Produce the requested human-readable artifact using applicable, supported voice and structure guidance.

1. Identify the audience, purpose, supplied facts, and required format from the task. Apply the active `Writing Voice Profile` whenever writing an artifact for a person to read; preserve attribution and wording where quoted material, `Source Record` exports, third-party text, or destination house-style requirements constrain the task.
2. Resolve one complete explicit, `repo_root`, `user_home`, or shipped default `Writing Voice Profile` bundle (`skills/write-like-me/assets/default-profile/`) using [shared storage](rule-storage.md). Read `VOICE.md`, optional `lint-rules.json`, and relevant approved examples only from that selected bundle; interpret them with the [profile schema](guide-profile-schema.md). Do not borrow another `repo_root`'s profile or create a `.nyssa-ai/` profile directory during drafting.
3. Follow explicit task directions and required destination standards, then the appropriate context mode and approved preferences. Draft without changing facts, commitments, intent, or uncertainty. Use [drafting and review](guide-drafting-and-review.md) to compare style and meaning separately, and run the deterministic style checker (`python "<skill-dir>/scripts/lint_style.py" lint <draft-file> --json`) to catch configured hard errors (em-dashes, `"it's like an X, but with Y"` phrasing, banned terms such as `load-bearing`) and configurable warnings ($>2$ adverbs in a paragraph).
4. Present useful finished text in the requested form. If no personalized `repo_root` or `user_home` profile exists and the shipped default profile (`assets/default-profile/`) was used, briefly state that limitation and offer [voice setup](workflow-maintain.md) while still completing the draft. Do not claim an evidence-backed personal voice match when personalized evidence is absent or sparse.

Ordinary drafting reads profile files and leaves their bytes unchanged. Route explicit requests to learn or save preferences to [maintain voice profile](workflow-maintain.md); acceptance of this draft alone does not authorize profile updates, example retention, or sending/publishing the text.

---

## Verification

Before reporting completion of any personal-voice drafting task:
- [ ] Confirm all supplied facts, commitments, dates, constraints, quoted material, and uncertainty levels match the source request without fabrication or drift.
- [ ] Confirm voice guidance was resolved atomically from one precedence-selected `Writing Voice Profile` bundle (`explicit pointer` $\rightarrow$ `repo_root` $\rightarrow$ `user_home` $\rightarrow$ shipped default `assets/default-profile/`) without cross-scope merging or probing retired `.nyssaai`/`.nyssa` paths.
- [ ] Confirm the deterministic style checker (`scripts/lint_style.py`) passes with zero hard errors on the drafted prose.
- [ ] Confirm `VOICE.md`, `lint-rules.json`, and curated example files remain completely unmodified (read-only during drafting).
- [ ] If no personalized `Writing Voice Profile` bundle was present (falling back to the shipped default profile), confirm the limitation was disclosed honestly without claiming an evidence-backed personal match.
