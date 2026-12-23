---
name: agent-package-manager
description: >-
  **ORCHESTRATOR SKILL**: Exclusive owner of cross-host agent plugin and skill package management (`APM`), orchestrating Microsoft `apm` CLI (`apm.yml`, `apm.lock.yaml`, marketplaces, `apm outdated`, `apm update`, `apm install --frozen`) and bundled `scripts/apm.py` (`list`, `search`, skill/hook toggles, Guided Setup, Doctor, Chat/Web UI, catalog publishing).
  USE FOR: "what plugins are installed", "are my plugins up to date", "find or search a skill", "install or update agent plugins with apm", "apm outdated", "manage apm marketplaces", "enable or disable a skill", "toggle plugin hooks", "check host package drift", "run plugin setup wizard", "run agent-skills doctor", "publish agent package".
  INVOKES: references/workflow-*.md, scripts/apm.py.
  DO NOT USE FOR: Python/npm/pip OS library installs, file moves (`manage-file-operations`), PARA vaults (`manage-vault`), voice drafting (`write-like-me`), or telemetry backfill (`agent-telemetry`).
---

# Agent Package Manager (`APM`) & Unified Setup / Doctor

> [!IMPORTANT] Scope Directive
> Exclusive cross-host **Agent Package Manager (`APM`)** owner across all NyssaAI plugins. **Microsoft `apm` CLI** (`~/.apm/apm.yml`, `apm.lock.yaml`, and `post-install` `sync-harnesses.py`) is the single package install, update, pin, and uninstall authority across all `apm-managed` hosts (`claude`, `gemini-antigravity`, `codex`, `copilot`). Bundled [apm.py](scripts/apm.py) handles `<300ms` local machine inventory (`list`), unified marketplace + `skills.sh` discovery (`search`), native per-plugin `skills` and `hooks` toggles, `doctor`, `setup`, Chat/Web UI, catalog publishing, and non-APM host fallback (`hermes`).

## Triage Matrix

| User Intent | Workflow | Command |
| :--- | :--- | :--- |
| **List all installed plugins & skills (`<300ms`)** | [workflow-microsoft-apm.md](references/workflow-microsoft-apm.md) | `python "<skill-dir>/scripts/apm.py" list` *(add `--json` for scripts)* |
| **Find / search skills across marketplaces & `skills.sh`** | [workflow-microsoft-apm.md](references/workflow-microsoft-apm.md) | `python "<skill-dir>/scripts/apm.py" search <query> [--owner <org>]` |
| **Check upstream updates or marketplaces** | [workflow-microsoft-apm.md](references/workflow-microsoft-apm.md) | `apm outdated -g` / `apm marketplace list` / `apm marketplace browse <mkt>` |
| **Install, update, pin, or remove (`apm-managed`)** | [workflow-microsoft-apm.md](references/workflow-microsoft-apm.md) | `apm install\|update\|uninstall -g <pkg>` *(120s timeout; `--skill <slug>` for subskills)* |
| **Toggle or inspect plugin hooks per host** | [workflow-chat-ui.md](references/workflow-chat-ui.md) | `python "<skill-dir>/scripts/apm.py" hooks list\|enable\|disable\|diff\|apply` |
| **Toggle individual skills & startup tokens** | [workflow-chat-ui.md](references/workflow-chat-ui.md) | `python "<skill-dir>/scripts/apm.py" skills list\|enable\|disable <name>` |
| **Check host drift, run doctor, or guided setup** | [workflow-install-and-sync.md](references/workflow-install-and-sync.md) | `python "<skill-dir>/scripts/apm.py" doctor [--repair <host\|all>]` / `setup [--apply]` |
| **Interactive Chat UI (Linux default) / Web UI** | [workflow-chat-ui.md](references/workflow-chat-ui.md) | `python "<skill-dir>/scripts/apm.py" chat` / `apm.py web` *(never use `chat` for `list`)* |
| **Non-APM fallback (`hermes`) or scaffold/pack/publish** | [workflow-publish-package.md](references/workflow-publish-package.md) | `python "<skill-dir>/scripts/apm.py" init\|pack\|publish` *(or `install` for `hermes`)* |

## Invariants

1. **Microsoft `apm` Single Authority**: Install, update, and remove packages across `apm-managed` hosts exclusively via Microsoft `apm` (`apm install -g <owner>/<repo> --skill <slug>` instead of `npx skills add`). Never route read-only inventory queries to `apm.py chat --json`.
2. **Three-Scope Storage & Non-Destructive Projection**: Never write `.nyssa-ai/` inside `vault_root` or self-load inside `repo_root`. Filter native per-plugin `hooks.json` / `hooks/hooks.json` and `skills/` from `~/.nyssa-ai/packages/store/` snapshots so user-authored `settings.json` and `config.toml` entries stay untouched.

## Troubleshooting

- **Missing or drifted hooks after `apm update`**: Inspect `~/.apm/logs/scripts.log` and run `apm.py hooks diff` / `apply` or `apm.py doctor --repair <host>`.
- **Provenance warnings (`!npx`, `!local`, `!git-url`)**: Adopt `!npx` skills into `apm.yml` via `apm install -g <owner>/<repo> --skill <slug>`.

## Verification

- [ ] `scripts/apm.py list` renders the 2-block 9-column machine inventory in `<300ms` with `0` host drift and `0` broken symlinks.
- [ ] Pre/post `sha256sum` confirms user-authored hooks and MCP entries in `~/.claude/settings.json` and `~/.codex/config.toml` remain intact.
- [ ] Zero `.nyssa-ai/` or package directories were written inside `vault_root` or self-loaded into `repo_root`.
