# NyssaAI Agent Skills

Version: **0.9.3** (see [authoritative glossary](docs/GLOSSARY.md) and [latest evaluation](evals/LATEST.md)).

Six canonical skills share one maintained source tree at `repo_root`, a concise [startup foundation](skills/manage-file-operations/references/foundation-file-management.md), a [writing voice convention](rules/writing-voice.md), an interactive **Chat UI** (`apm.py chat`, default on Linux), and a zero-dependency four-tab Local Loopback Web Console (`http://127.0.0.1:<port>`) with headless `--json` parity. The vault schema applies to `vault_root` (supporting PARA, Standard, and custom folder layouts); detailed runbooks and references load on demand.

| Skill | Pattern | Scope & Workflows |
| --- | --- | --- |
| [agent-package-manager](skills/agent-package-manager/SKILL.md) | Sibling Facade Skill | Exclusive owner of cross-host agent package management (`APM`) across NyssaAI plugins: orchestrates both Microsoft `apm` CLI (`apm.yml`, `apm.lock.yaml`, marketplaces, `apm deps list`, `apm outdated`, `apm update`, `apm install --frozen`, and per-agent preferences in `.nyssa-ai/agent-skills/config.json`) and bundled `scripts/apm.py` (`lock.json`, marketplace-cache discovery across Claude Code and Codex, canonical `nyssa-baseline.md` deduplication, zero-token skill/hook toggles, `Home & Doctor`, and `Guided Setup`). |
| [file-triage](skills/file-triage/SKILL.md) | Sibling Facade Skill | Classify and route unclassified files from the vault inbox or external drop folders (such as `Downloads` or `Desktop`) into the user's active Vault Folder Schema with dry-run GFM plan previews, move-by-default hash verification (`--copy` optional), raw `.eml`/`.ics` byte preservation, and automatic MOC sync (`scripts/triage_files.py`). |
| [manage-file-operations](skills/manage-file-operations/SKILL.md) | Peer Skill | Safely move, rename, copy, import, or archive existing content, resolve destination collisions, repair relative Markdown links and path-qualified wikilinks, and resume interrupted operations across `Project` (`repo_root`), Global runtime, and `Vault` (`vault_root`). Its `references/foundation-file-management.md` owns the shared startup foundation. |
| [manage-vault](skills/manage-vault/SKILL.md) | Sibling Facade Skill | Manage a user vault (`vault_root`, PARA or Standard/custom folder schema) aligned with `daily-tasks` work records: L0/L1 MOC indexing (`references/workflow-mocs.md`), note reconciliation (`references/workflow-reconcile.md`), canonical `4-archives/` transitions (`references/workflow-archive.md`), navigation (`references/workflow-navigate.md`), and `Source Record` imports (`references/workflow-import-records.md`), delegating inbox/drop-folder triage to `file-triage`. |
| [write-like-me](skills/write-like-me/SKILL.md) | Sibling Facade Skill | Draft or rewrite communications in the user's authentic voice (`references/workflow-draft.md`) and establish, inspect, calibrate, or update scoped `Writing Voice Profile` bundles (`references/workflow-maintain.md`). |
| [agent-telemetry](skills/agent-telemetry/SKILL.md) | Sibling Facade Skill | Seal coding-harness telemetry credentials (`otel.json`), broker sealed auth to the official Langfuse MCP server (`langfuse` + `langfuse-docs` + `?toolsets=`) and `@langfuse/cli`, delegate `langfuse/skills` (`langfuse` + `migrate-to-langfuse`) installation without duplicates, wire cross-host hooks and `Capture Rules` (`PostHog` User Paths, `Langfuse`, `OTLP`), and backfill transcripts with debug-grade Langfuse v4 spans and per-turn watermarks via `Tab 4: Telemetry & Stores` (`scripts/otel_traces.py`). |

## Three-Scope Model (`Global`, `Project`, `Vault`)

See [`docs/GLOSSARY.md`](docs/GLOSSARY.md) for full definitions:

- **`Global` (`~/.nyssa-ai/`, `user_home`)**: Machine-wide personal defaults (`~/.nyssa-ai/agent-skills/config.json`), encrypted multi-store telemetry keys (`Langfuse`, `PostHog`, `OTLP`), global `APM` package lockfile (`~/.nyssa-ai/packages/lock.json`), fallback `Writing Voice Profile` (`~/.nyssa-ai/agent-skills/writing-voice/`), and machine-local `runtime/` logs, watermarks, and backups (`~/.nyssa-ai/agent-skills/runtime/`).
- **`Project` (`<repo_root>/.nyssa-ai/`, optional)**: Active Git repository or workspace containing tracked source, one root `.temp/` scratch folder, and optional project overrides (`<repo_root>/.nyssa-ai/agent-skills/config.json`, team `Writing Voice Profile`, and workspace packages) that layer over `Global` without stealing `runtime/` logs. Never self-loads `.agents/`, `.hermes/`, or `artifacts/`.
- **`Vault` (`vault_root`, optional)**: Shared Markdown PARA vault (`0-inbox/`, `1-projects/`, `2-areas/`, `3-resources/`, `4-archives/`). Pure content only: zero `.nyssa-ai/` config or runtime files are ever stored inside `vault_root` (only disposable scratch at `vault_root/.temp/`).
- *(Internal guardrail: installed plugin directories remain strictly read-only at runtime.)*

## `manage-vault` and `daily-tasks` Vault Alignment

`manage-vault` shares `vault_root` cleanly with `daily-tasks`:

1. **Structured Work Records (`RecordKind`)**: Records with `type` in `project`, `milestone`, `task`, `blocker`, or `daily-plan` are governed by `state` (`ProjectState`, `MilestoneState`, `TaskState`: `not-started | in-progress | completed | cancelled`; `BlockerState`: `open | resolved`) and `## Definition of Done` (`- [ ]` / `- [x]` checklists):
   - Projects: `1-projects/YYYY.MM.DD-<slug>/project-index.md` (canonical `daily-tasks` folder) or existing `1-projects/<slug>/`
   - Milestones: `mN-<slug>/mN-<slug>.md`
   - Tasks: `tN-<slug>.md` (project root or milestone folder)
   - External Blockers: `blockers/bN-<slug>.md`
   - Daily Plans: `2-areas/daily-plans/YYYY.MM.DD-daily-plan.md`
2. **Knowledge Notes (`document-maturity`)**: Non-plan area notes (`2-areas/`) and reusable resource notes (`3-resources/`) use `document-maturity` (`draft`, `current`, `deprecated`, `historical`, `archived`, `template`, `fixture`). Structured `daily-tasks` work records do not require `document-maturity`, and `references/workflow-reconcile.md` preserves valid `daily-tasks` records in place rather than rewriting them into prose notes. The retired `task-state` frontmatter key is never written (recognized read-only only during authorized legacy migrations). See [vault conventions](skills/manage-vault/references/guide-vault-conventions.md) and [frontmatter schemas](skills/manage-vault/references/guide-frontmatter-schemas.md#legacy-metadata-compatibility).
3. **Inbox Filing & `Source Record` Retention**: Filing from `0-inbox/` keeps one canonical working copy at its resolved PARA destination without creating an inbox shadow archive. Email and calendar services govern live source state; retain local snapshots only when requested or required as durable evidence. See [source record destinations](skills/manage-vault/references/guide-folder-conventions.md#source-record-destinations).

## `harness-adapter` Packaging and Activation

Canonical plugin source lives under `skills/`, `rules/`, `hooks/`, and `harness-adapters/`. Root `harness-adapter` manifests (`plugin.json`, `hooks.json`, `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.cursor-plugin/plugin.json`, `.tessl-plugin/plugin.json`, and `gemini-extension.json`) stay synchronized via `python3 scripts/assemble.py write`.

`scripts/assemble.py` **never** writes `.agents/`, `.hermes/`, or `artifacts/` into `repo_root`. Instead, `python3 scripts/assemble.py write` updates tracked root `harness-adapter` manifests in place and stages host distribution bundles under `--output-dir` (defaulting to `<repo_root>/.temp/dist/`):

- `.temp/dist/portable/`: portable cross-host bundle with root manifests, `hooks/`, `always_on` `rules/`, and `skills/`.
- `.temp/dist/antigravity/`: Antigravity plugin bundle with `hooks.json`, `hooks/session-start.py`, and `always_on` `rules/` (installed to a target workspace's `.agents/plugins/agent-skills/`).
- `.temp/dist/hermes/`: Hermes Agent plugin bundle using `harness-adapters/hermes/plugin.py` (installed to a target workspace's `.hermes/plugins/agent-skills/`).

`python3 scripts/assemble.py check` verifies exact synchronization of tracked manifests and staged bundles and fails if `.agents/`, `.hermes/`, or `artifacts/` appear inside `repo_root`.

| Host | `harness-adapter` Route | Activation Notes |
| --- | --- | --- |
| Antigravity CLI / 2.0 / IDE | Staged `.temp/dist/antigravity/` installed to target workspace `.agents/plugins/agent-skills/` or Global `~/.gemini/config/plugins/agent-skills/` ([docs](https://antigravity.google/docs/plugins)). | `hooks.json` registers `SessionStart` by default; opt-in telemetry stop hooks wire via `otel_traces.py hooks apply --hosts antigravity`. `gemini-extension.json` is separate Gemini CLI metadata. |
| Codex | Root `.codex-plugin/plugin.json` + staged `.temp/dist/portable/` ([docs](https://developers.openai.com/plugins/build/plugins)). | Install via supported catalog/install flow and trust `hooks/hooks.json` for `SessionStart`. |
| Claude Code & Cowork | `.claude-plugin/plugin.json` + `skills/` and `hooks/hooks.json` ([docs](https://code.claude.com/docs/en/plugins-reference)). | Install via Claude plugin manager or `--plugin-dir` outside `repo_root`. |
| OpenClaw | Install compatible bundle with `openclaw plugins install <package-path>` ([docs](https://docs.openclaw.ai/plugins/bundles)). | Markdown skills load directly without a custom runtime shim. |
| Hermes Agent | Staged `.temp/dist/hermes/` from `harness-adapters/hermes/plugin.py` installed to target `.hermes/plugins/agent-skills/` ([docs](https://hermes-agent.nousresearch.com/docs/user-guide/features/plugins)). | Install into target workspace/home plugin path (`HERMES_ENABLE_PROJECT_PLUGINS=true`). |
| Cursor & Grok Bot | `.cursor-plugin/plugin.json` + `skills/` ([docs](https://cursor.com/docs/reference/plugins)). | Grok Bot shares the Cursor package without `SessionStart` hooks (foundation loads on demand). |

See the [coverage matrix](evals/matrix.json) and [latest evaluation](evals/LATEST.md) for exact per-host verification evidence.

## Configuration, Telemetry, and `Writing Voice Profile` Bundles

`NyssaAI.Configuration` resolves canonical static plugin settings at `.nyssa-ai/agent-skills/config.json` layered `user_home` (`~/.nyssa-ai/agent-skills/config.json`) $\rightarrow$ `repo_root` (`<repo_root>/.nyssa-ai/agent-skills/config.json`). Retired `.nyssaai` and `.nyssa` directory names are never probed automatically (accepted only when explicitly passed by the user for one-off migration), and `NYSSA_PLUGIN_STATE_DIR` is retired. Opt-in usage telemetry defaults to `"telemetry": { "enabled": false }` in `config.json`; zero `usage/` directories or files are created unless `telemetry.enabled === true` (writing `<runtime_root>/usage/events.jsonl` when enabled).

`write-like-me` stores atomic `Writing Voice Profile` bundles (`VOICE.md`, optional `lint-rules.json`, optional `examples/`) at `~/.nyssa-ai/agent-skills/writing-voice/` (`user_home`) or `<repo_root>/.nyssa-ai/agent-skills/writing-voice/` (`repo_root`). Atomic bundle selection resolves explicit task pointer $\rightarrow$ `repo_root` override $\rightarrow$ `user_home` fallback without merging files across scopes. Disposable calibration comparisons and recovery snapshots belong under `<repo_root>/.temp/agent-skills/writing-voice/` (or `<runtime_root>/.temp/agent-skills/writing-voice/` / `<user_home>/.temp/agent-skills/writing-voice/`). See [scoped storage](skills/write-like-me/references/rule-storage.md) for privacy verification and safe write rules.

## Development, Testing, and Evaluation

```bash
python3 scripts/assemble.py write
python3 scripts/assemble.py check
python3 evals/run.py validate
python3 evals/report.py check
pytest test/unit test/use_case
```

Raw evaluation exports and failed attempt diagnostics live in gitignored `.temp/evals/{results,attempts}/`; durable human-readable summaries and verified receipts live in tracked [`evals/reports/`](evals/reports/) and [`evals/LATEST.md`](evals/LATEST.md). See [`evals/README.md`](evals/README.md) for full suite documentation.

Licensed under the [Apache License 2.0](LICENSE) © 2026 NyssaAI. See [CHANGELOG.md](CHANGELOG.md) for release history.
