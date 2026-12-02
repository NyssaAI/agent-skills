# Default Writing Voice Profile

> [!IMPORTANT] Scope Directive
> Shipped read-only baseline `Writing Voice Profile` fallback inside `plugin_root` (`skills/write-like-me/assets/default-profile/VOICE.md`). Owns all human-readable baseline voice, structure, punctuation, and factual-hygiene defaults when neither an explicit pointer, a `repo_root` override (`<repo_root>/.nyssa-ai/agent-skills/writing-voice/`), nor a `user_home` profile (`~/.nyssa-ai/agent-skills/writing-voice/`) exists. It does NOT own machine-enforced linter thresholds (owned by `lint-rules.json`), claim calibrated personal resemblance, or allow in-place mutation.

## Scope
- Baseline read-only fallback profile shipped with `write-like-me`.
- Applies when no personalized `repo_root` or `user_home` `VOICE.md` is present.
- Limitation: Because this is the shipped baseline rather than a user-calibrated profile, always disclose that the shipped default profile was applied and do not claim an evidence-backed personal match.

## Explicit preferences
- Use plain, direct language and concrete verbs.
- Avoid formulaic contrast/analogy framing (`"It's like an X, but with/for Y"`).
- Avoid AI writing tells and architectural clichés (`load-bearing`, `delve`, `tapestry`, `testament`, `underscore`, `pivotal`, `crucial`, `foster`).
- Keep adverb density low (at most 2 `-ly` adverbs per paragraph); replace weak verb+adverb pairs with stronger verbs.

## Voice characteristics
- Lead with the core point, answer, or requested action in the opening sentence.
- Keep sentences concise and vary length naturally without rhetorical padding.
- Prefer active voice and specific nouns over abstract modifiers.

## Structure & Formatting
- **Punctuation**: Use standard punctuation (commas, periods, colons, parentheses); never use Unicode em-dashes (`—`, `\u2014`) or ASCII double/triple-hyphen em-dash substitutes (`--`, `---`) in prose.
- **Paragraphs**: Start paragraphs with a clear thesis sentence, then add supporting detail.
- **Bulleted lists**: Introduce an idea with a concise paragraph, then use bulleted lists to be specific about a set of ideas (typically 3–5 items).
- **Enumerated lists**: Use numbered lists to clearly show a process or sequence.
- **Task lists**: Format action/task lists with a `Tasks:` header followed by indented checkbox items (unless a destination schema such as Markdown/GitHub requires `- [ ]`):
  ```text
  ToDos:
    [ ] Name of the task
    [ ] Name of the next task
  ```

## Context modes
- **Email**: Include a brief greeting, concise context in short paragraphs, and a clear next step or request.
- **Chat**: Deliver the message in one or two direct sentences; omit formal greetings and sign-offs unless requested.
- **Documents & Memos**: Open with the conclusion or recommendation, followed by structured supporting evidence.

## Factual & Epistemic Hygiene
- Preserve all supplied facts, dates, numbers, commitments, and uncertainty qualifiers (`may`, `might`, `uncertain`, `pending`) exactly as supplied; never upgrade tentative facts into commitments or add unsupported enthusiasm.
- State requested actions, owners, and deadlines explicitly.
- Preserve quoted material, third-party text, and native `Source Record` payloads verbatim without rewriting them into personal voice.

## Evidence and confidence
- Shipped baseline defaults (uncalibrated to personal user samples); deterministic checks enforced by `lint-rules.json` via `scripts/lint_style.py`.
- Task instructions and destination house-style rules always take precedence over these baseline defaults.
