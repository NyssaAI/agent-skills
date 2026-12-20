---
id: F-01.04
group: "01"
status: completed
---

# F-01.04 Scaffold and Publish Verified Agent Packages to Catalog Registries

## Summary

Scaffold compliant multi-host package skeletons, run pre-publish packaging and security checks, generate SHA-256 release manifests, and publish versioned entries to GitHub releases or catalog registries.

## User Need

Skill authors creating reusable capabilities for their team or the public ecosystem need `APM` to scaffold a valid multi-host package structure and verify plus publish clean, checksum-pinned releases without leaking `.temp/`, `.nyssa-ai/`, or machine-local paths.

## Conceptual Context

- [C-07: Cross-Host Agent Package Lifecycle, Lockfiles & Non-Destructive Host Merge](../../concepts/c-07-agent-package-lifecycle-and-lockfile-sync.md): Scaffolds multi-host packages, runs pre-publish verification, and publishes SHA-256 catalog releases.

## Use Cases

None yet.

## Scope

- Add `apm init <pkg-dir>` to scaffold a multi-host package skeleton (`plugin.json`, `skills/<name>/SKILL.md` with `Scope Directive` and `## Verification`, flat typed `references/`, `scripts/assemble.py`, `.gitignore`, and Waza trigger task templates).
- Add `apm pack` and `apm publish` running mandatory pre-flight gates: multi-host manifest sync, zero skill-escaping links, zero machine-local path or secret leaks, exclusion of `.temp/`, `.nyssa-ai/`, `evals/`, and `test/`, and deterministic SHA-256 archive + file-tree digest generation.
- Update or emit a catalog registry index entry (`catalog.json` entry with package name, version, description, supported hosts, download URI, and SHA-256 digest) and optionally publish a tagged release archive via `gh release` when authorized.

## Out of Scope

- Publishing unverified packages that fail packaging, link-reachability, or secret-leak checks.

## Inputs

- Target package directory, `plugin.json` metadata, destination catalog file or registry endpoint, and optional `--dry-run` flag.

## Outputs

- Scaffolded multi-host package tree (`apm init`), clean `.temp/dist/` release archive with SHA-256 manifest (`apm pack`), and updated catalog registry JSON entry (`apm publish`).

## Acceptance

- A package created via `apm init` passes `scripts/validate.py` and `apm pack` out of the box with zero findings.
- `apm pack` and `apm publish` fail closed with non-zero exit status if any secret pattern, machine-local path, skill-escaping link, or `.nyssa-ai/` file is present.

## Dependencies

- `F-00.02`
- `F-01.01`
- `F-07.01`
