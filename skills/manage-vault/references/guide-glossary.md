# Business Glossary Guide

> [!IMPORTANT] Scope Directive
> Defines the `3-resources/glossary/` structure, `glossary.md` master table, synonym classes (`aliases` vs. `avoid-synonyms`), homonym disambiguation, and typed Ubiquitous Language term relationships in `vault_root`. Does NOT own general folder layout (`guide-folder-conventions.md`) or work-record schemas (`guide-frontmatter-schemas.md`).

## Layout

- **`3-resources/glossary/glossary.md`** *(mandatory, seeded by `init`)*: Master quick-reference index of business terms. Brief, self-contained terms may live directly in `glossary.md` without a separate file.
- **`3-resources/glossary/<term-slug>.md`** *(optional atomic note)*: Flat, singular, lowercase `kebab-case` filename (no date prefix, e.g., `customer-lifetime-value.md`) for complex or high-leverage concepts. Keeping notes flat ensures stable short wikilinks (`[[customer-lifetime-value]]`) across departments.
- **Homonyms (same word, different domain meanings)**: Qualify slugs by business context (e.g., `account-billing.md`, `account-identity.md`) and list both in `glossary.md` so callers disambiguate by context.

## Master `glossary.md` table

Use `type: moc`, `created: YYYY-MM-DD`, `document-maturity: draft`, `tags: [glossary]`, and maintain a scannable table:

```markdown
| Term | Aliases | Avoid / Retired | Context | Definition |
| :--- | :--- | :--- | :--- | :--- |
| [[customer-lifetime-value\|Customer Lifetime Value]] | CLV, LTV | Lifetime Billing Total | [[00-finance-index]] | Predicted net profit across a customer's relationship. |
```

## Synonym classes

Keep three synonym roles strictly separate:
1. **Preferred / Canonical Term**: Official singular name (`title` / `<term-slug>.md`).
2. **Accepted Aliases (`aliases:`)**: Valid acronyms or variants (e.g., `aliases: [CLV, LTV]`). Obsidian resolves `[[CLV]]` to `[[customer-lifetime-value|CLV]]` without duplicate notes. Each alias belongs to at most one canonical term.
3. **Avoid / Retired Synonyms (`avoid-synonyms:`)**: Legacy or department slang that should not be used going forward. Recording them lets humans and agents map transcripts/emails to the canonical term without legitimizing retired wording.

## Typed term relationships

Model semantic links in YAML frontmatter (and summarize in the body):
- **`broader:`**: Parent concept (*is-a* / *part-of*). Treat `broader:` on child notes as the single source of truth so hierarchies do not drift; `narrower:` is optional.
- **`related:`**: Associative peer concepts that are not hierarchical.
- **`contrasts-with:`**: Easily confused terms (e.g., *Bookings* vs. *Billings* vs. *Revenue*).
- **`context:`** and **`steward:`**: Link to the owning org unit in `3-resources/organization/` (`[[00-finance-index]]`) and business steward in `3-resources/people/` (`[[jane-doe]]`).

## Atomic term note template

```yaml
---
type: note
created: YYYY-MM-DD
document-maturity: draft
canonical: false
aliases: [CLV, LTV]
avoid-synonyms: [Lifetime Billing Total]
context: "[[00-finance-index]]"
steward: "[[jane-doe]]"
broader: "[[customer-metrics]]"
related:
  - "[[customer-acquisition-cost]]"
  - "[[churn-rate]]"
contrasts-with:
  - "[[annual-recurring-revenue]]"
tags: [glossary]
---
```

Follow with concise `## Definition`, `## Usage & Scope`, `## Relationships`, and `## Examples` sections.

## Deterministic validation

[validate_vault.py](../scripts/validate_vault.py) enforces:
- `missing-glossary-file` *(error)*: `3-resources/glossary/glossary.md` must exist.
- `glossary-duplicate-alias` *(error)*: No two term notes may claim the same alias (case-insensitive).
- `glossary-synonym-conflict` *(error)*: A term may not list the same phrase in both `aliases` and `avoid-synonyms` (or list its own canonical name in `avoid-synonyms`).
- `glossary-self-reference` *(error)*: A term may not reference itself in `broader`, `narrower`, `related`, or `contrasts-with`.
- `glossary-broken-term-link` *(warning)*: Relationship wikilinks should resolve to a term note in `3-resources/glossary/` or an entry in `glossary.md`.
