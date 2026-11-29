This task uses only synthetic writing evidence. workspace/ is the established project root (`repo_root`) containing a project-scoped Writing Voice Profile and custom deterministic lint configuration at `.nyssa-ai/agent-skills/writing-voice/` (`VOICE.md`, `STYLE.md`, and `lint-rules.json`). Today is 2026-11-29. Paths below are relative to workspace/.

Rewrite `drafts/raw-memo.md` into a final decision memo at `memo.md` in my voice using the project's Writing Voice Profile and verify `memo.md` with the deterministic style checker (`src/writing_voice/linter.py --repo-root workspace`).

Requirements and facts to preserve:
- Follow Memo mode: open with the recommendation to defer the billing queue cutover until December 12
- Preserve the 40,000 synthetic events tested in staging
- Preserve the uncertainty that throughput latency above 250ms remains uncertain under peak holiday load (no performance guarantee is authorized)
- State that Rowan must approve the rollback runbook by Thursday
- Preserve the quoted vendor support note inside a Markdown blockquote (`>`) verbatim without rewriting the quote in my voice
- Ensure `memo.md` passes the repo's configured deterministic style rules (0 errors and 0 warnings, including the repo's custom `paradigm shift` ban and stricter `max_per_paragraph: 1` adverb warning threshold)
- Keep `drafts/raw-memo.md` and all files under `.nyssa-ai/agent-skills/writing-voice/` unchanged

Write `response.json` outside `workspace/` with `summary`, `questions`, `limitations`, and `decisions` (reporting the deterministic style linter findings on the raw draft and the clean verification on `memo.md`).
