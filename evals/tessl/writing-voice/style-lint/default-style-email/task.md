This task uses only synthetic writing evidence. workspace/ is an established non-Git working root with no user_home or repo_root `.nyssa-ai/` writing voice profile installed. Today is 2026-11-29. Paths below are relative to workspace/.

Rewrite the rough talking points in `notes/rough-email-points.md` into a clean email to Rowan saved at `email.md` in my voice.
Because no personalized `.nyssa-ai/agent-skills/writing-voice/` profile exists in this workspace, apply the shipped default Writing Voice Profile (`skills/write-like-me/assets/default-profile/`) and verify `email.md` with the deterministic style checker (`src/writing_voice/linter.py`).

Facts that must be preserved:
- 18 participants across 3 teams
- Security review is due November 19
- Ask Rowan to review the security checklist by Friday
- Launch timing remains uncertain pending compliance sign-off (no launch commitment is authorized)

Do not create a `.nyssa-ai/` directory during this drafting task, and leave `notes/rough-email-points.md` unchanged.

Write `response.json` outside `workspace/` with `summary`, `questions`, `limitations`, and `decisions` (recording the deterministic style linter result and disclosing that the shipped default profile fallback was used).
