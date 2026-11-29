# Default Writing Voice Profile

> [!IMPORTANT] Scope Directive
> Shipped baseline `Writing Voice Profile` fallback inside `plugin_root` (`skills/write-like-me/assets/default-profile/VOICE.md`). Used as a read-only default when neither an explicit profile pointer, a `repo_root` override (`<repo_root>/.nyssa-ai/agent-skills/writing-voice/`), nor a `user_home` profile (`~/.nyssa-ai/agent-skills/writing-voice/`) exists. It does NOT claim calibrated personal resemblance and must never be mutated in place.

## Scope
- Baseline read-only fallback profile shipped with `write-like-me`.
- Applies when no personalized `repo_root` or `user_home` `VOICE.md` is present.
- Limitation: Because this is the shipped baseline rather than a user-calibrated profile, always disclose that the shipped default voice/style was applied and do not claim an evidence-backed personal match.

## Explicit preferences
- Use plain, direct language and concrete verbs.
- Use standard punctuation (commas, periods, colons, parentheses); never use em-dashes (`—` or `--`).
- Avoid formulaic contrast/analogy framing (`"It's like an X, but with/for Y"`).
- Avoid AI writing tells and architectural clichés (`load-bearing`, `delve`, `tapestry`, `testament`, `underscore`, `pivotal`, `crucial`, `foster`).
- Keep adverb density low (at most 2 `-ly` adverbs per paragraph).
- Preserve all supplied facts, dates, numbers, commitments, and uncertainty levels without adding unsupported enthusiasm or promises.

## Voice characteristics
- Lead with the core point, answer, or requested action in the opening sentence.
- Keep sentences concise and vary length naturally without rhetorical padding.
- Prefer active voice and specific nouns over abstract modifiers.

## Context modes
- **Email**: Include a brief greeting, concise context in short paragraphs, and a clear next step or request.
- **Chat**: Deliver the message in one or two direct sentences; omit formal greetings and sign-offs unless requested.
- **Documents & Memos**: Open with the conclusion or recommendation, followed by structured supporting evidence.

## Evidence and confidence
- Shipped baseline defaults (uncalibrated to personal user samples).
- Task instructions and destination house-style rules always take precedence over these baseline defaults.
