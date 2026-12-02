# Synthetic Memo Voice Profile

## Scope
- Project-scoped profile for technical architecture memos in `workspace/`.

## Explicit preferences
- Use direct, plain language with active verbs.
- Never use em-dashes (`—` or `--`), `"it's like an X, but with Y"` analogies, or banned clichés (`load-bearing`, `delve`, `tapestry`, `paradigm shift`).
- Keep `-ly` adverbs to at most 1 per paragraph (enforced by project `lint-rules.json`).
- Preserve quoted customer or vendor feedback verbatim inside Markdown blockquotes (`>`).

## Context modes
- **Documents & Memos**: Open with the recommendation or conclusion in the first paragraph, followed by concise supporting evidence and explicit next steps.
