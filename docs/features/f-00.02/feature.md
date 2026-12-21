---
id: F-00.02
group: "00"
status: completed
---

# F-00.02 Assemble Staged Multi-platform harness-adapter Packages Outside Repository Root

## Summary

Synchronize tracked root host manifests from `plugin.json` and stage `portable`, `antigravity`, and `hermes` distributions in `.temp/dist/` without polluting `repo_root`.

## User Need

Plugin maintainers shipping skills across eleven AI coding hosts need one deterministic assembly command that keeps every host descriptor synchronized without triggering accidental self-loading inside the source repository.

## Conceptual Context

- [C-02: Multi-platform harness-adapter Packaging & Host Smoke Verification](../../concepts/c-02-multi-host-harness-adapter-packaging.md): Synchronizes root host manifests and stages `portable`, `antigravity`, and `hermes` distributions in `.temp/dist/`.

## Use Cases

None yet.

## Scope

- Project version, author, license, repository, keyword, and hook metadata from `plugin.json` across `hooks.json`, `hooks/hooks.json`, `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.cursor-plugin/plugin.json`, `.tessl-plugin/plugin.json`, and `gemini-extension.json`.
- Synchronize `rules/file-management.md` and `AGENTS.md` startup blocks from `skills/manage-file-operations/references/foundation-file-management.md` and `rules/writing-voice.md`.
- Build clean staged host distributions (`portable`, `antigravity`, and `hermes`) under `<repo_root>/.temp/dist/` or an explicit `--output-dir`.
- Provide a read-only `check` mode that fails on any manifest drift or forbidden `.agents/`, `.hermes/`, or `artifacts/` directory inside `repo_root`.

## Out of Scope

- Installing third-party packages into target user hosts (covered by `Group 01`).

## Inputs

- Canonical `plugin.json`, `skills/`, `rules/`, `hooks/`, and `harness-adapters/hermes/plugin.py` inside `repo_root`.
- Optional `--output-dir` staging path.

## Outputs

- Synchronized root `harness-adapter` manifests and `AGENTS.md` rule markers.
- Staged `portable`, `antigravity`, and `hermes` distribution trees free of test, evaluation, documentation, and `.temp/` development artifacts.

## Acceptance

- Running `python scripts/assemble.py write` followed by `python scripts/assemble.py check` exits `0` with zero byte drift across Windows and Linux line endings.
- Staged distributions exclude `docs/`, `evals/`, `test/`, `CHANGELOG.md`, `.nyssa-ai/`, and `.temp/`.
- Presence of `.agents/`, `.hermes/`, or `artifacts/` inside `repo_root` causes `assemble.py check` to exit non-zero.

## Dependencies

- `F-00.01`
