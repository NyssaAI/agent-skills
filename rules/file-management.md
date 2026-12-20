---
trigger: always_on
description: Core file-management naming and safety rules.
---

# File-management foundation

> [!IMPORTANT] Scope Directive
> File-management invariants, naming, `.temp/` scratch, Three-Scope configuration (`Global`, `Project`, `Vault`), and PARA basics (`writing-voice.md` owns voice).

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

## PARA Vault & Work-Record Basics

- **Do** apply PARA only in **`Vault`** (`vault_root`, local schemes first), giving each item one active home (`PARA Category`: `1-projects/`, `2-areas/`, `3-resources/`, `4-archives/`) by operational use, aligned with `daily-tasks` (`RecordKind`: `project`, `milestone`, `task`, `blocker`, `daily-plan`) via `state` (never `task-state`).
- **Do** use `para-vault` for `Inbox Capture` filing, vault organization, reconciliation, archiving, `Map of Content (MOC)` indexing, or `Source Record` imports; never classify by age, format, `document-maturity`, or `canonical`.
