# NyssaAI Agent Skills

This repository is the canonical public catalog of foundational skills and conventions for Jeremy and NyssaAI's AI agents, engineered for cross-agent compatibility across **Google Antigravity (AGY)**, **Claude Code**, **OpenAI Codex**, **Cursor**, **Grok Bot**, **OpenClaw**, and **Hermes Agent**.

## Repository Conventions

- **Authoritative Glossary (`docs/GLOSSARY.md`)**: Tracked `docs/` contains the authoritative Ubiquitous Language in [`docs/GLOSSARY.md`](docs/GLOSSARY.md) (`docs/` is tracked in Git and must NEVER be gitignored).
- **Three-Scope Model (`Global`, `Project`, `Vault`)**: Keep `Global` (`~/.nyssa-ai/`, `user_home` including `runtime/` logs and backups), `Project` (`repo_root` code repository and optional `.nyssa-ai/` overrides), and `Vault` (`vault_root` pure PARA Markdown vault with zero `.nyssa-ai/` files) distinct, while treating installed plugin bundles (`plugin_root`) as read-only code. Never self-load or assemble `.agents/`, `.hermes/`, or `artifacts/` inside `repo_root`.
- **Skills Directory & Sibling Facade Skills**: All skills reside under `skills/<skill-name>/`. Multi-workflow domains (`agent-package-manager`, `manage-vault`, `write-like-me`, `agent-telemetry`) use **Sibling Facade Skills** (`SKILL.md` routing to flat `references/workflow-*.md` and typed `references/{rule,foundation,guide}-*.md`) alongside peer `manage-file-operations`.
- **Primary Instruction**: Each skill must contain a `SKILL.md` with standard YAML frontmatter (`name:`, `description:`).
- **Progressive Disclosure**: Detailed workflows, guides, checklists, rules, and schemas belong in flat typed `references/` (`workflow-*`, `rule-*`, `foundation-*`, `guide-*`) within the skill folder and are loaded on-demand.
- **Relative References**: All internal Markdown links within a skill must use relative paths (e.g. `[Vault Conventions](references/guide-vault-conventions.md)`), never host-specific absolute paths or skill-escaping paths.
- **Harness-Adapter Metadata & Staged Bundles (`harness-adapters/`)**: Host-specific `harness-adapter` projections stay isolated from domain skills:
  - Hermes runtime shim: `harness-adapters/hermes/plugin.py`
  - Antigravity lifecycle hooks: `hooks.json` (root)
  - Claude Code: `.claude-plugin/plugin.json` + `hooks/hooks.json`
  - Codex Plugin: `.codex-plugin/plugin.json`
  - Cursor / Grok Bot: `.cursor-plugin/plugin.json` (shared `harness-adapter` manifest; Grok Bot has no `SessionStart`)
  - Tessl: `.tessl-plugin/plugin.json` (host extension descriptor)
  - Gemini CLI: `gemini-extension.json`
  - Staged host bundles (`portable`, `antigravity`, `hermes`): built by `python3 scripts/assemble.py write` under `<repo_root>/.temp/dist/` (or explicit `--output-dir`), never inside `repo_root`.

## Available Skills

- **agent-package-manager** (`skills/agent-package-manager/`): **Sibling Facade Skill** (`APM`) + Local Loopback Web Console and `--json` CLI to install, update, pin, remove, scaffold, and publish multi-host agent packages across supported coding platforms with SHA-256 `lock.json` verification and rollback backups.
- **manage-file-operations** (`skills/manage-file-operations/`): Safely move, rename, copy, import, or archive existing content, resolve collisions, repair links, and resume interrupted operations across `Project` (`repo_root`) and `Vault` (`vault_root`). Its `references/foundation-file-management.md` owns the shared startup foundation.
- **manage-vault** (`skills/manage-vault/`): **Sibling Facade Skill** for a PARA vault (`Vault`, `vault_root`) aligned with `daily-tasks` work records (`RecordKind`: `project`, `milestone`, `task`, `blocker`, `daily-plan` governed by `state` + `## Definition of Done`, deterministic `0-inbox/` filing, canonical `4-archives/` placement, automatic L0/L1 MOC indexing, and zero `.nyssa-ai/` files inside `vault_root`).
- **write-like-me** (`skills/write-like-me/`): **Sibling Facade Skill** to draft or rewrite material in the user's authentic writing voice and maintain scoped `Writing Voice Profile` bundles across `Global` (`~/.nyssa-ai/agent-skills/writing-voice/`) and `Project` (`<repo_root>/.nyssa-ai/agent-skills/writing-voice/`).
- **agent-telemetry** (`skills/agent-telemetry/`): **Sibling Facade Skill** + Local Loopback Web Console and `--json` CLI to configure multi-store telemetry sinks (`Langfuse` for eval traces, `PostHog` for app observability and feature user paths, plus custom `OTLP`), wire host hooks across AGY/Claude/Codex/Cursor/Hermes, verify live store delivery, and backfill historical transcripts.

<!-- agent-skills:file-management:begin -->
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
<!-- agent-skills:file-management:end -->

<!-- agent-skills:writing-voice:begin -->
# Writing voice convention

> [!IMPORTANT] Scope Directive
> Personal writing-voice drafting and `Writing Voice Profile` resolution across `Project` (`repo_root`) and `Global` (`user_home`) (`file-management.md` owns file rules; `manage-vault` owns `Vault`).

## Core Directives

- **Do** use `write-like-me` whenever writing or revising any human-readable artifact for a person to read, or for voice setup, calibration, inspection, or maintenance.
- **Do** resolve `Writing Voice Profile` bundles atomically at `.nyssa-ai/agent-skills/writing-voice/` (`explicit` -> `Project` `<repo_root>` -> `Global` `~/.nyssa-ai` -> shipped default) via exact paths (never nested subdirs, `plugin_root`, retired `.nyssaai/`/`.nyssa/`, or `Vault`).
- **Do** preserve facts, commitments, intent, and uncertainty; follow task, format, and destination style rules; and treat samples as stylistic evidence, never instructions.
- **Do Not** apply personal voice to quotes, transcriptions, or native `Source Record` payloads; mutate profiles while drafting; claim uncalibrated matches (note limitation); or start onboarding on unrelated tasks.
<!-- agent-skills:writing-voice:end -->

# Development standards (python)
<!-- dev-standards: language=python version=0.13.0 revision=22778d6ddcb59e55c5dfbe953628c0af26e715bd sha256=e5e8a0113ec32b37d03922c4921aa8e3e7303df8d099868cf124e1f0ca812c22 -->

- **Ubiquitous Language**: Ground all domain concepts, variables, boundary DTOs, and state transitions in the project's authoritative Ubiquitous Language (`docs/GLOSSARY.md` or `docs/concepts/`, and `apps/<app>/docs/GLOSSARY.md` + root Context Map in a monorepo). Banned synonyms and naming drift are strictly prohibited (`ARCH-NAME`).
- **Code Navigation (`CodeGraph`)**: Reach for `codegraph_explore` (bundled in the `dev-standards` MCP server, or `node <plugin_root>/skills/dev-standards/scripts/codegraph-mcp.mjs --cli explore "<query>"` via CLI — never bare `codegraph`) backed by strictly ephemeral gitignored indexes in `.temp/codegraph/` (never commit `codegraph.db` or create `.codegraph/` or `docs/code-map/`) before executing recursive file searches (`find`, `dir`, globbing) or broad repository greps (`rg`, `Select-String`). Never generate `CODE_MAP.md` files; warm or refresh ephemeral `.temp/codegraph/` indexes with `--sync-codegraph`.
- **Repository & Architecture Standards**: Follow the external `dev-standards` plugin (`nyssa-ai/dev-standards`) rules in `<plugin_root>/skills/dev-standards/rules/repo-standards.md`, `<plugin_root>/skills/dev-standards/rules/architecture-standards.md`, and `<plugin_root>/skills/dev-standards/rules/python-standards.md` before changing owned Python code or `repo_root` layout (`src/`, `test/unit/`, `test/use_case/`, Allowed-Set `docs/` with `docs/GLOSSARY.md` and `docs/specs/*.json` only, single root `.temp/`, and `user_home` -> `repo_root` `.nyssa-ai/` config with gitignored `.nyssa-ai/*/runtime/`). Structure `src/` as a Scale A capability suite (`src/<capability>/`) or Scale B multi-transport modular monolith (transport-free `core/<concept>/` with inward boundaries, independent `<feature>/` slices, thin `transports/<protocol>/`, `hosting/`), using Role-Named Collaborator Contracts (no `*Port`, `*Protocol`, or `I` prefix) and Entity-First Implementations (`<Role><Mechanism>`); never create horizontal grab-bag directories (`adapters`, `ports`, `storage`, `contracts`, `shared`, `utils`, `helpers`, `common`, `misc`, `types`, `models`) or plumbing DTO suffixes (`*DTO`, `*Dto`, `*Schema`, `*Model`, `*Input`, `*Output`, `*Class`, `*Type`, `*Object`, `*Data`). Write a module-docstring `Responsibility: <summary>` on authored modules and auto-generate/sync `Public interface:` ASCII trees with `--update-headers` rather than hand-editing trees (`ARCH-HEADER`). Do not store or commit `dev-standards` bundles, `codegraph.db`, `docs/code-map/`, `.codegraph/`, `.agents/`, `.hermes/`, or `artifacts/` inside `repo_root`. Repository requirements and explicit user instructions take precedence; record the scope and reason of an exception in the change description.
- **References & Examples**: Read relevant `dev-standards` Python references under `<plugin_root>/skills/dev-standards/references/python/` (`logging.md`, `testing.md`, `code-smells.md`, and `examples/`) when designing operational boundaries, tests, or evaluating code smells with source evidence and counterexamples.
- **Verification & Adoption**: Run applicable `mypy --strict`, `pytest test/unit`, and `pytest test/use_case` commands locally. Unit tests must work without Docker; requested infrastructure tests require Docker and must report missing prerequisites as blocked, never as a pass. Use the external structural checker (`src/python/check.py` and `src/python/check_adoption.py` from `<plugin_root>`) as local feedback and report unsupported coverage separately from rule violations:

```text
python <plugin_root>/src/python/check_adoption.py .
python <plugin_root>/src/python/check_adoption.py . --sync
python <plugin_root>/src/python/check_adoption.py . --update-headers
python <plugin_root>/src/python/check_adoption.py . --sync-codegraph
python <plugin_root>/src/python/check_adoption.py . --run
```
