# Default Editorial & Style Standards

> [!IMPORTANT] Scope Directive
> Shipped baseline editorial standards (`skills/write-like-me/assets/default-profile/STYLE.md`) companion to the default `VOICE.md` and deterministic style checker (`lint-rules.json`). Enforces factual fidelity, clarity, and anti-slop hygiene when no custom `STYLE.md` overrides it.

## Factual & Epistemic Hygiene
- Preserve uncertainty qualifiers (`may`, `might`, `uncertain`, `pending`) exactly as supplied; never upgrade tentative facts into commitments.
- State requested actions, owners, and deadlines explicitly.
- Preserve quoted material, third-party text, and native `Source Record` payloads verbatim without rewriting them into personal voice.

## Deterministic Style Rules (Enforced by `src/writing_voice/linter.py`)
- **Hard Errors (`error`)**:
  - **No Em-Dashes (`no-em-dash`)**: Do not use Unicode em-dashes (`—`, `\u2014`) or ASCII double/triple-hyphen em-dash substitutes (`--`, `---`) in prose. Use commas, parentheses, colons, or separate sentences instead.
  - **No `"It's like X, but with Y"` Phrasing (`no-like-x-but-with-y`)**: Avoid formulaic pitch/analogy constructions such as `"It's like [an] X, but with/for/without Y"`. State what the subject is and does directly.
  - **No Banned Clichés & AI Tells (`banned-terms`)**: Never use banned clichés or AI-slop terms such as `load-bearing` / `load bearing`, `delve`, `tapestry`, `testament`, `underscore`, `pivotal`, or `foster`.
- **Configurable Warnings (`warning`)**:
  - **Paragraph Adverb Density (`max-adverbs-per-paragraph`)**: Flag any paragraph containing more than 2 `-ly` adverbs (default threshold: `max_per_paragraph: 2`). Replace weak verb+adverb pairs with stronger verbs.
