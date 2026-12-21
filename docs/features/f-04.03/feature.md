---
id: F-04.03
group: "04"
status: completed
---

# F-04.03 Validate Mandatory PARA Directories and SKOS Glossary Structure

## Summary

Scaffold and verify mandatory lowercase `kebab-case` PARA folders, `people/` and `organization/` indexes, and `3-resources/glossary/` SKOS term tables via a deterministic CLI.

## User Need

Vault owners and agents need an instant, zero-dependency CLI (`validate_vault.py`) that scaffolds new vaults consistently and catches folder-naming drift, misplaced `.nyssa-ai/` directories, or malformed glossary entries before broken conventions spread.

## Conceptual Context

- [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md): Scaffolds and validates lowercase `kebab-case` PARA folders, `people/` and `organization/` links, and Ubiquitous Language glossary rules.

## Use Cases

None yet.

## Scope

- Provide `skills/manage-vault/scripts/validate_vault.py` (`init` and `validate`) backed by `src/manage_vault/` using Python stdlib only.
- Enforce required top-level `PARA Category` folders (`0-inbox/` through `4-archives/`), mandatory `2-areas/` folders (`calendar/`, `daily-plans/`, `decisions/`, `email/`, `meetings/`), and mandatory `3-resources/` folders (`glossary/`, `goals/`, `organization/`, `people/`, `rules/`, `templates/`).
- Check lowercase `kebab-case` folder and `.md` stem rules, structured area date-folder conventions, `3-resources/people/00-people-index.md` and `organization/` cross-links, and zero `.nyssa-ai/` presence inside `vault_root`.
- Validate `3-resources/glossary/glossary.md` master tables and optional flat `<term-slug>.md` atomic term notes across synonym classes (`aliases` vs. `avoid-synonyms`), homonym disambiguation, and SKOS relationships.

## Out of Scope

- Deep Markdown frontmatter field validation and cross-vault link-target resolution (covered by `F-04.04`).

## Inputs

- Target `vault_root` path, optional `--config` overrides, and subcommand (`init` with optional `--seed-indexes`, or `validate` with optional `--json` and `--fail-on-warnings`).

## Outputs

- Scaffolded `vault_root` directory tree (on `init`) or structured `VaultReport` JSON and exit code (`0` pass, `1` error findings) listing rule IDs, severities, paths, and fix suggestions.

## Acceptance

- Running `validate_vault.py init <vault_root> --seed-indexes` followed by `validate_vault.py validate <vault_root>` exits `0` with zero errors.
- Placing a `.nyssa-ai/` folder, uppercase folder name, or malformed `3-resources/glossary/` entry inside `vault_root` produces a deterministic error finding with an actionable suggestion.

## Dependencies

- `F-00.01`
