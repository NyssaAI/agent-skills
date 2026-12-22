---
id: F-01.01
group: "01"
status: completed
---

# F-01.01 Install and Pin Multi-Host Agent Packages with Lockfile Verification

## Summary

Resolve, install, update, pin, list, and remove agent skill and plugin packages across Antigravity, Claude Code, Codex, Cursor, OpenClaw, and Hermes from registries, GitHub tags, or local folders with SHA-256 `lock.json` verification.

## User Need

Developers using multiple AI coding hosts need a dedicated `Agent Package Manager (APM)` skill (`skills/agent-package-manager/SKILL.md`) and CLI so installing or pinning a skill package once deploys and tracks it consistently across every host with cryptographic lockfile integrity.

## Conceptual Context

- [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md): Resolves, installs, updates, pins, lists, and removes packages across hosts with SHA-256 `lock.json` integrity.

## Use Cases

None yet.

## Scope

- Ship top-level skill `skills/agent-package-manager/SKILL.md`, typed workflow references, bundled `scripts/apm.py` CLI backed by `src/package_manager/`, and Waza trigger suite `evals/waza/skills/agent-package-manager/`.
- Support both Microsoft `apm` CLI workflows (`apm deps list`, `apm outdated`, `apm install --frozen`, `apm update`, marketplaces, and `.nyssa-ai/agent-skills/config.json` `"apm"` agent preferences) and bundled `scripts/apm.py` `install`, `update`, `pin`, `unpin`, `list`, `verify`, and `remove` operations at `global` (`user_home`) or `workspace` scope across `AGY`, `Claude Code`, `Codex`, `Cursor` / `Grok Bot`, `OpenClaw`, and `Hermes Agent` (including native Claude/Codex marketplace-cache discovery and canonical `agent-skills`-first `rules/nyssa-baseline.md` deduplication).
- Resolve packages from three source kinds: catalog registries (NyssaAI catalog or user-configured registry URLs), GitHub repositories/tags (`github:owner/repo@vX.Y.Z`), and local directory paths.
- Record and verify exact package metadata (package ID, source URI, resolved SemVer/ref, pinned boolean, installed host list, and SHA-256 content tree digest) in `~/.nyssa-ai/packages/lock.json` (or `<workspace>/.nyssa-ai/packages/lock.json`).

## Out of Scope

- Host hook/MCP config file merging internals (`F-01.02`), interactive TUI matrix rendering (`F-01.03`), and catalog publishing (`F-01.04`).

## Inputs

- Package specifier (`<name>`, `<name>@<version>`, `github:<owner>/<repo>@<ref>`, or local path), target scope (`global` or `workspace`), optional `--hosts` filter, and `--pin` or `--dry-run` flags.

## Outputs

- Installed or removed host package directories, updated `lock.json` with verified SHA-256 digests, and structured JSON operation receipt.

## Acceptance

- Installing a pinned package writes verified entries across selected hosts and records its SHA-256 tree digest in `lock.json`; tampered package bytes fail `apm verify` and block silent overwrite.
- `apm update` skips `--pin`-locked packages unless explicitly unpinned or targeted with `--force-unpin`.
- `apm install` refuses to target `vault_root` or create self-loaded `.agents/` / `.hermes/` trees inside a package's own source `repo_root`.

## Dependencies

- `F-00.01`
- `F-00.02`
