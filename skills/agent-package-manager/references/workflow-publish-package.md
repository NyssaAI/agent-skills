# Workflow: Scaffold, Pack, and Publish Agent Packages

> [!IMPORTANT] Scope Directive
> Governs scaffolding multi-host hybrid agent packages (`init`), auditing security and path hygiene (`pack`), and publishing versioned SHA-256 entries to catalog registries (`publish`). Does NOT own installing packages onto local coding hosts (see [workflow-install-and-sync.md](workflow-install-and-sync.md)).

## Procedure

1. **Scaffold Compliant Skeleton (`init`)**:
   - Run `python "<skill-dir>/scripts/apm.py" init <target-dir> --name <kebab-slug> --version 0.1.0 --json`.
   - Confirm `plugin.json`, `skills/<slug>/SKILL.md` (with `Scope Directive` and `## Verification`), flat `references/`, and `rules/` exist.
2. **Audit Hygiene and Pack Archive (`pack`)**:
   - Run `python "<skill-dir>/scripts/apm.py" pack <package-dir> --output-dir <staging-dir> --json` (keep `<staging-dir>` inside `.temp/`).
   - `pack` fails closed if any file contains secret tokens (`sk-lf-*`, `phc_*`, `ghp_*`, `AKIA*`), machine-local paths, skill-escaping links, or forbidden directories (`.nyssa-ai/`, `.temp/`, `.agents/`, `.hermes/`, `artifacts/`).
3. **Publish Versioned Catalog Entry (`publish`)**:
   - Run `python "<skill-dir>/scripts/apm.py" publish <package-dir> --catalog <catalog.json> --output-dir <staging-dir> --json`.
   - Inspect the resulting `archive_sha256` and `tree_sha256` digests written into `catalog.json`.

## Verification

- [ ] `scripts/apm.py pack` exits `0` with `"findings": []` and zero secret or local-path leaks.
- [ ] `catalog.json` records the published semantic version, archive path, `archive_sha256`, and `tree_sha256`.
- [ ] Staging outputs reside inside `.temp/` rather than polluting tracked package directories.
