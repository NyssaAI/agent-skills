---
id: F-00.01
group: "00"
status: completed
---

# F-00.01 Resolve Three-Scope Paths and Layered Plugin Configuration

## Summary

Separate personal defaults, project repositories, and PARA knowledge vaults across three user-facing scopes (**Global** `~/.nyssa-ai/`, **Project** `<repo_root>/.nyssa-ai/`, and **Vault** `vault_root`) with deep-merged JSON configuration from Global (`user_home`) to Project (`repo_root`) and default Global `runtime/` custody.

## User Need

Developers and autonomous agents working across repositories and personal knowledge vaults need clean storage boundaries and layered settings so project overrides work predictably without jumping runtime state into code repos or leaking config files into vaults or installed plugin folders.

## Conceptual Context

- [C-01: Three-Scope Configuration, Storage Boundaries & Local Web/CLI Experience](../../concepts/c-01-three-scope-configuration-and-storage-boundaries.md): Resolves Global, Project, and Vault scope boundaries, layered `config.json` merging, and default Global `runtime/` custody on startup.

## Use Cases

None yet.

## Scope

- Enforce the three user-facing scopes (`Global` at `user_home`, optional `Project` at `repo_root`, and optional `Vault` at `vault_root`) plus internal read-only `plugin_root` protection across startup session injection and deterministic Python helpers.
- Load and deep-merge static `.nyssa-ai/agent-skills/config.json` settings in strict order from Global (`user_home`) to Project (`repo_root`).
- Keep mutable `runtime/` state inside Global `~/.nyssa-ai/agent-skills/runtime/` by default unless overridden via `--runtime-root`, `NYSSA_RUNTIME_ROOT`, an active persona workspace (`SOUL.md` plus `IDENTITY.md`), or `runtimeRoot` in `config.json`.
- Reject automatic probing of retired `.nyssaai/` and `.nyssa/` directory names and ignore retired `NYSSA_PLUGIN_STATE_DIR`.

## Out of Scope

- Writing `.nyssa-ai/` files inside `vault_root` or `plugin_root`.
- Outbound multi-store telemetry export (covered by `Group 06`).

## Inputs

- Process working directory, Global `user_home`, optional Project `repo_root`, and optional `--runtime-root` or `NYSSA_RUNTIME_ROOT` overrides.
- Optional `.nyssa-ai/agent-skills/config.json` files at Global (`user_home`) and Project (`repo_root`).

## Outputs

- Merged runtime configuration dictionary and resolved `runtime/` directory path.
- Injected startup foundation context enforcing three-scope and `.temp/` scratch invariants.

## Acceptance

- Repository `config.json` keys override matching `user_home` keys while preserving unmentioned `user_home` settings.
- Persona directories containing `SOUL.md` and `IDENTITY.md` isolate mutable plugin state under `<persona_cwd>/.nyssa-ai/agent-skills/runtime/`.
- Zero `.nyssaai/` or `.nyssa/` legacy folders are probed automatically, and `plugin_root` and `vault_root` receive zero `.nyssa-ai/` writes.

## Dependencies

None.
