---
id: F-07.02
group: "07"
status: completed
---

# F-07.02 Run Headless Host Startup Probes with Pinned Evaluation Receipts

## Summary

Install staged distributions into isolated `.temp/` sandboxes, execute native host CLI startup and skill invocation probes (`H01` to `H03`), and emit fresh `Candidate SHA-256`-pinned receipts.

## User Need

Maintainers preparing a plugin release need an automated smoke-probe runner that exercises available host CLIs outside `repo_root` and records candidate-pinned startup evidence in `evals/LATEST.md`.

## Conceptual Context

- [C-02: Multi-platform harness-adapter Packaging & Host Smoke Verification](../../concepts/c-02-multi-host-harness-adapter-packaging.md): Automates isolated sandbox installs and headless CLI startup probes tied to the active candidate digest.

## Use Cases

None yet.

## Scope

- Provide a headless host-probe runner (`src/host_doctor/startup_probe.py` and `evals/probe_hosts.py`) that stages `.temp/dist/{portable,antigravity,hermes}` packages into isolated `<repo_root>/.temp/evals/sandboxes/<host>/` workspaces outside `repo_root`.
- Detect locally installed host CLIs (`codex`, `claude`, `agy`, `openclaw`, `hermes`) and execute standardized `H01` to `H03` startup-foundation, ordinary-task non-interference, and skill-routing probes while reporting unavailable or unauthenticated hosts honestly as `incomplete` or `unverified`.
- Record raw probe diagnostics under gitignored `.temp/evals/{results,attempts}/` and update verified receipts pinned to the active `Candidate SHA-256` for `python evals/report.py generate` and `evals/report.py check`.

## Out of Scope

- Faking or claiming verified `SessionStart` execution on static-only hosts when no native runtime trace was captured.

## Inputs

- Staged `.temp/dist/` packages, `evals/matrix.json`, `evals/host-probes.md` (`H01` to `H03`), and locally installed host CLIs.

## Outputs

- Isolated probe transcripts in `.temp/evals/results/`, verified `Candidate SHA-256`-pinned summary receipts in `evals/reports/`, and refreshed `evals/LATEST.md`.

## Acceptance

- Every probe executes inside an isolated `.temp/evals/sandboxes/` workspace so repository `AGENTS.md` files never mask broken plugin startup hooks.
- Missing host CLIs or expired host credentials produce an explicit `incomplete` or `unverified` attempt record and never forge a passing row in `evals/LATEST.md`.
- Changing any packaged skill or manifest invalidates prior candidate digests until fresh receipts matching the new `Candidate SHA-256` are generated.

## Dependencies

- `F-00.02`
- `F-00.03`
- `F-07.01`
