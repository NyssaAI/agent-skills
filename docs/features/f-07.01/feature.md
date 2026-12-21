---
id: F-07.01
group: "07"
status: completed
---

# F-07.01 Validate Plugin Packaging Conformance and Waza Trigger Precision

## Summary

Verify Allowed-Set `docs/` hygiene, flat typed `references/` reachability, multi-host manifest synchronization, and positive and near-neighbor negative Waza trigger suites across all exported skills.

## User Need

Contributors modifying skills, references, or host descriptors need fast local and CI checks that block broken links, escaped skill paths, drifted host manifests, machine-local path leaks, or ambiguous skill triggers before merge.

## Conceptual Context

- [C-02: Multi-platform harness-adapter Packaging & Host Smoke Verification](../../concepts/c-02-multi-host-harness-adapter-packaging.md): Enforces directory allowlists, reference reachability, manifest parity, and Waza trigger specifications across all exported skills.

## Use Cases

None yet.

## Scope

- Enforce top-level directory and file allowlists, Allowed-Set `docs/` lockdown (including `docs/design/`), LF line-ending rules, UTF-8 no-BOM encoding, and zero machine-local path leaks via `scripts/validate.py` (`evals/plugin_checks.py`).
- Verify that every `SKILL.md`, `rules/*.md`, and `references/*.md` file carries a `> [!IMPORTANT] Scope Directive`, every `SKILL.md` and `workflow-*.md` carries `## Verification`, and all relative links resolve inside their own skill directory without escaping.
- Validate single-`TestCase` Waza trigger tasks (`evals/waza/skills/*/tasks/*.yaml`, positive and near-neighbor negative per exported skill) alongside 24 deterministic filesystem and PARA verifier cases (`evals/run.py validate`).

## Out of Scope

- Live external host CLI execution across installed coding platforms (covered by `F-07.02`).

## Inputs

- `repo_root` source tree, `evals/waza/` trigger specs, and `evals/verifiers/` behavioral test cases.

## Outputs

- Pass/fail validation summary reporting total checks executed and exact rule/path findings on any violation.

## Acceptance

- `python scripts/validate.py`, `python scripts/assemble.py check`, and `python evals/run.py validate` exit `0` on both Windows and Linux CI runners.
- Introducing a skill-escaping link (`../manage-vault/...`), a disallowed `docs/` file, a missing `Scope Directive`, or a duplicate Waza task ID causes `scripts/validate.py` to exit non-zero.

## Dependencies

- `F-00.02`
