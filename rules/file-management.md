---
trigger: always_on
description: Core file-management naming and safety rules.
---

# File-management foundation

> [!IMPORTANT] Scope Directive
> File-management invariants, naming, `.temp/` scratch, Three-Scope configuration (`Global`, `Project`, `Vault`), and layout-agnostic `vault_root` conventions (`writing-voice.md` owns voice).

## File Operations & Naming

- **Do** follow user instructions and local schemes before defaults without inventing top-level folders; keep names/extensions unless requested, using `kebab-case` for new items (`YYYY.MM.DD-slug` true creation/production dates on time-bound deliverables, never invented/import dates).
- **Do Not** overwrite before checking identity/collisions, remove sources before verifying targets/links, or delete retained items without authorization (archive instead); use `manage-file-operations` to move, rename, copy, import, archive, resolve collisions, or resume work.

## Temporary Scratch (`.temp/`)

- **Do** isolate disposable work and staged builds in `.temp/` at `Project` (`<repo_root>/.temp/`) or `Vault` (`<vault_root>/.temp/`), and global backups in `Global` runtime (`~/.nyssa-ai/<plugin>/runtime/`); never write scratch in tracked folders, `artifacts/`, or `plugin_root`.

## Three-Scope Configuration (`Global`, `Project`, `Vault`)

- **Do** layer `.nyssa-ai/<plugin>/config.json` from **`Global`** (`~/.nyssa-ai/<plugin>/config.json`, `user_home`) to **`Project`** (`<repo_root>/.nyssa-ai/<plugin>/config.json`) with non-persisted task overrides; keep `plugin_root` read-only.
- **Do** keep `runtime/` in **`Global`** (`~/.nyssa-ai/<plugin>/runtime/`), overriding only via `--runtime-root`, `NYSSA_RUNTIME_ROOT`, persona dirs (`SOUL.md`+`IDENTITY.md`), or `config.json` `runtimeRoot` (never jumping into `Project` repos).
- **Do** keep telemetry opt-in (`telemetry.enabled: false` default): create zero `usage/` dirs/files unless `telemetry.enabled === true`.
- **Do Not** auto-probe retired `.nyssaai/`/`.nyssa/` (explicit migration only), read `NYSSA_PLUGIN_STATE_DIR`, put `.nyssa-ai/` in **`Vault`** (`vault_root`, pure content + `vault_root/.temp/`), or ship private config/secrets/scratch.

## Vault Scope & Work-Record Basics

- **Do** treat **`Vault`** (`vault_root`) as the user's primary user-files root (`para`, `standard`, or `custom` spanning-tree schema; lowercase `kebab-case` folders, `YYYY.MM.DD-<slug>` dated topics, universal MOCs, archiving, and Ubiquitous Language glossary), aligned with `daily-tasks` (`RecordKind`: `project`, `milestone`, `task`, `blocker`, `daily-plan`) via `state` (never `task-state`).
- **Do** use `manage-vault` for inbox filing, schema validation, reconciliation, archiving, MOCs, glossary, or `Source Record` imports; never assume PARA folders in non-PARA vaults.
