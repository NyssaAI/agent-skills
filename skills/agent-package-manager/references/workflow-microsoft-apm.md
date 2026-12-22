# Workflow: Microsoft Agent Package Manager (`apm` CLI)

> [!IMPORTANT] Scope Directive
> Governs the operational lifecycle of the **Microsoft Agent Package Manager (`apm`)** CLI across global (`-g` / `~/.apm/apm.yml`) and repository (`apm.yml` / `apm.lock.yaml`) scopes, including first-run agent discovery and per-agent treatment preferences in `.nyssa-ai/agent-skills/config.json`, marketplace management, plugin-first cross-agent inventories, updates, frozen CI installs, and dependency audits. Does NOT own `scripts/apm.py` Chat UI / Web Console skill toggles (`workflow-chat-ui.md`) or package scaffolding and publishing (`workflow-publish-package.md`).

## 1. First-Run Setup & Saved Agent Preferences

Before inventorying or mutating packages with Microsoft `apm`, check layered configuration:
- Global: `~/.nyssa-ai/agent-skills/config.json` (`"apm"` block)
- Project override (optional): `<repo_root>/.nyssa-ai/agent-skills/config.json`
- Legacy read-only fallback: if neither file defines `"apm"` and `~/.nyssa-ai/vps-operations/config.json` contains an `"apm"` block, migrate it into `~/.nyssa-ai/agent-skills/config.json` (`0600`) so `agent-skills` is the sole owner.

Verify CLI and private GitHub access:
```bash
apm --version
gh auth status
```

Discover installed harnesses using explicit known paths only (never scan `~` recursively or probe retired `.nyssaai/` or `.nyssa/` paths):
```bash
for path in \
  "$HOME/.claude" "$HOME/.claude/plugins" \
  "$HOME/.gemini" "$HOME/.gemini/config/plugins" \
  "$HOME/.codex" "$HOME/.cursor" "$HOME/.copilot" \
  "$HOME/.config/opencode" "$HOME/.hermes" "$HOME/.apm"; do
  [ -e "$path" ] && echo "FOUND: $path"
done
```

Confirm each discovered agent's treatment (`apm-managed`, `read-only-inventory`, `plugin-builder-managed`, or `ignore`) and save under `"apm"` in `~/.nyssa-ai/agent-skills/config.json` with `0600` permissions and zero plaintext secrets. Only mutate agents marked `"apm-managed"`.

## 2. Marketplaces

List, register, browse, or remove marketplaces:
```bash
apm marketplace list
apm marketplace add NyssaAI/plugin-marketplace
apm marketplace add NyssaAI/plugin-marketplace-private
apm marketplace browse nyssaai
apm marketplace browse nyssaai-private
apm marketplace remove <marketplace-name>
```

Note: `apm marketplace check` validates a marketplace author repository containing a `marketplace:` block in `apm.yml`; use `apm marketplace list` and `apm marketplace browse <name>` for client-side verification.

## 3. Plugin-First Cross-Agent Inventory & Outdated Checks

Inspect installed dependencies and check upstream versions:
```bash
# Global scope (-g)
apm deps list -g
apm outdated -g

# Repository scope (apm.yml + apm.lock.yaml)
apm deps list
apm outdated
```

Note: `apm list` lists runnable scripts declared in `apm.yml` and does not accept `-g`; always use `apm deps list` / `apm deps list -g` to inspect installed packages.

Cross-reference each non-ignored agent's `pluginsPath` (such as `~/.claude/plugins/installed_plugins.json`, `~/.gemini/config/plugins/`, `~/.codex/plugins/cache/`, or `~/.hermes/plugins/`) with `apm marketplace browse <name>`, and present results **plugin-first** with each non-ignored agent as a column:
1. Header line: APM CLI version, active config path, and registered marketplaces.
2. Shared / Marketplace Plugins table: `Plugin | Marketplace | Latest | <Agent 1> (<treatment>) | <Agent 2> (<treatment>) | ...` (flagging `*(outdated)*`, `*(disabled)*`, or `-` when not installed).
3. Agent-Specific Plugins & Skills table (when single-agent or local packages exist).
4. Summary line with counts of installed and outdated packages per agent.

## 4. Install, Update, Pin, Sync, Audit & Uninstall

```bash
# Global scope (-g)
apm install -g <plugin>@<marketplace>
apm update -g
apm uninstall -g <package>

# Repository scope (commit both apm.yml and apm.lock.yaml)
apm install
apm install --frozen
apm update
apm lock
apm uninstall <package>

# Targets, compilation, sync, and policy audit
apm targets
apm compile
apm sync --all-clients
apm audit --ci
```

- Reference secrets only via environment variables (`${VAR}`) in `apm.yml` `mcp` blocks, never as plaintext literals.
- When using a `post-install` multi-harness sync hook (`~/.apm/sync-harnesses.py`), ensure it prunes superseded version caches in `~/.claude/plugins/cache/`, `~/.codex/plugins/cache/`, and `~/.nyssa-ai/packages/store/`, and deduplicates identical `rules/nyssa-baseline.md` files by SHA-256 with `agent-skills` as the canonical keeper.

## 5. Operational Guardrails & Troubleshooting

- **Lifecycle Hook Logging & Timeouts (`~/.apm/logs/scripts.log`):** `apm update [-g]` and `apm install [-g]` invoke `lifecycle.post-install` hooks automatically and write hook stdout to `~/.apm/logs/scripts.log` rather than terminal output. When `~/.apm/sync-harnesses.py` builds multiple bundles via `scripts/assemble.py`, updates take 60 to 90+ seconds; set command timeouts to at least `120s` and inspect `~/.apm/logs/scripts.log` instead of running `sync-harnesses.py` a second time.
- **Cryptographic Config Checksums (`sha256sum`):** Record `sha256sum` digests (never `ls -la` size or timestamp checks) of `~/.claude/settings.json`, `~/.gemini/config/mcp_config.json`, and `~/.codex/config.toml` before and after package mutations to prove user-authored hooks and MCP entries remained byte-intact.
- **Bounded Host Inspection:** Never run unbounded `grep -rn` or multi-version `cat` globs across `~/.codex` (which stores multi-megabyte `*.sqlite` and `*.sqlite-wal` databases) or `~/.claude` caches, and never invoke the PyInstaller `apm` binary (`apm audit --file`) inside per-file loops; run `apm audit --no-drift -v` once or pre-filter non-ASCII files with Python `unicodedata`.
- **Review Hidden-Character Warnings Before `--strip`:** Always inspect the exact line flagged by `apm audit` before running `apm audit --strip`. Stripping a literal `U+FEFF` inside a BOM-removal regex (such as `.replace(/^<U+FEFF>/, '')` in third-party JS scripts) turns it into `.replace(/^/, '')` and introduces replay drift against `~/.apm/deployment-receipts/`.

## Verification

- [ ] Loaded `"apm"` preferences from `~/.nyssa-ai/agent-skills/config.json` (migrating any legacy `vps-operations/config.json` block) and mutated only `"apm-managed"` agents.
- [ ] Confirmed `apm --version` and `gh auth status` succeed, and `apm deps list [-g]` / `apm outdated [-g]` reflect intended versions with zero plaintext secrets in `apm.yml` or `apm.lock.yaml`.
- [ ] Confirmed multi-harness sync left only active plugin versions cached and kept a single canonical `rules/nyssa-baseline.md` per harness.
- [ ] Verified pre/post `sha256sum` parity on user host configs, checked `~/.apm/logs/scripts.log` `post-install` exit status, and reviewed any `apm audit` hidden-character findings before modifying deployed files.
