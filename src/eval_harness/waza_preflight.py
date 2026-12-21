"""Responsibility: Run Waza preflight checks, isolated bundle staging, and task workspace population.
Public interface:
+-- _populate_workspace_from_task(repo_root, task_path, task_doc, dest_dir)
+-- _resolve_external_host_run_dir(repo_root, run_id, output_dir)
+-- _stage_isolated_bundle(repo_root, bundle_dir)
`-- preflight(repo_root, skill, require_waza_cli)
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from eval_harness.waza_config import (
    ROOT,
    _load_module,
    _load_yaml_file,
    _normalize_skill_name,
    _require_safe_skill_name,
    _resolve_suite_tasks,
    _resolve_validate_script,
    _safe_slug,
    resolve_plugin_root,
)

def preflight(repo_root: Path, *, skill: str | None = None, require_waza_cli: bool = False) -> dict[str, object]:
    """Run $0 offline validation, Waza preflight, token checks, and mock trigger verification."""
    resolved_root = repo_root.resolve()
    validate_mod = _load_module("plugin_builder_validate", _resolve_validate_script())
    val_findings = validate_mod.validate(resolved_root)

    waza_bin = shutil.which("waza")
    waza_version: str | None = None
    cli_errors: list[str] = []
    suite_checks: list[dict[str, object]] = []

    if waza_bin is None and require_waza_cli:
        cli_errors.append("Required 'waza' CLI binary not found on PATH.")
    elif waza_bin is not None:
        ver_res = subprocess.run(
            [waza_bin, "--version", "--no-telemetry", "--no-update-check"],
            cwd=resolved_root,
            capture_output=True,
            text=True,
            check=False,
        )
        waza_version = ver_res.stdout.strip() or ver_res.stderr.strip()

        if (resolved_root / ".waza.yaml").is_file():
            tok_res = subprocess.run(
                [waza_bin, "tokens", "check", "--strict", "--no-telemetry", "--no-update-check"],
                cwd=resolved_root,
                capture_output=True,
                text=True,
                check=False,
            )
            if tok_res.returncode != 0:
                cli_errors.append(
                    f"waza tokens check --strict failed: {(tok_res.stdout + tok_res.stderr).strip()}"
                )

    waza_skills_dir = resolved_root / "evals/waza/skills"
    if waza_skills_dir.is_dir():
        for skill_dir in sorted(p for p in waza_skills_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
            if skill and skill_dir.name != skill:
                continue
            for suite_name, strict_flag in (("eval.yaml", True), ("behavior.yaml", False)):
                suite_file = skill_dir / suite_name
                if not suite_file.is_file():
                    continue
                rel_suite = suite_file.relative_to(resolved_root).as_posix()
                entry: dict[str, object] = {"suite_path": rel_suite, "preflight_ok": True, "mock_trigger_ok": None}
                if waza_bin is not None:
                    cmd = [waza_bin, "preflight", rel_suite, "--no-telemetry", "--no-update-check"]
                    if strict_flag:
                        cmd.append("--strict")
                    pf_res = subprocess.run(cmd, cwd=resolved_root, capture_output=True, text=True, check=False)
                    if pf_res.returncode != 0:
                        entry["preflight_ok"] = False
                        cli_errors.append(f"waza preflight failed for '{rel_suite}': {(pf_res.stdout + pf_res.stderr).strip()}")
                    if suite_name == "eval.yaml" and entry["preflight_ok"]:
                        (resolved_root / ".temp").mkdir(exist_ok=True)
                        with tempfile.TemporaryDirectory(prefix="waza-pf-", dir=resolved_root / ".temp") as tmp_dir:
                            out_json = Path(tmp_dir) / "triggers.json"
                            run_res = subprocess.run(
                                [waza_bin, "run", "-o", str(out_json), rel_suite, "--no-telemetry", "--no-update-check"],
                                cwd=resolved_root,
                                capture_output=True,
                                text=True,
                                check=False,
                            )
                            if run_res.returncode != 0 or not out_json.is_file():
                                entry["mock_trigger_ok"] = False
                                cli_errors.append(
                                    f"waza mock trigger run failed for '{rel_suite}': {(run_res.stdout + run_res.stderr).strip()}"
                                )
                            else:
                                payload = json.loads(out_json.read_text(encoding="utf-8"))
                                failed_cnt = int((payload.get("summary") or {}).get("failed", 0)) + int(
                                    (payload.get("summary") or {}).get("errors", 0)
                                )
                                entry["mock_trigger_ok"] = failed_cnt == 0
                                if failed_cnt > 0:
                                    cli_errors.append(f"waza trigger suite '{rel_suite}' had {failed_cnt} failing task(s).")
                suite_checks.append(entry)

    if skill and not suite_checks:
        cli_errors.append(f"No Waza suites found for skill '{skill}' under 'evals/waza/skills/{skill}/'.")

    passed = not val_findings and not cli_errors
    return {
        "passed": passed,
        "waza_cli": waza_version,
        "validate_findings": val_findings,
        "cli_errors": cli_errors,
        "suites": suite_checks,
    }


def _stage_isolated_bundle(repo_root: Path, isolated_dir: Path) -> Path:
    """Stage portable plugin bundle outside repo_root so evaluations never self-load repo_root/skills."""
    dist_out = isolated_dir / "dist"
    assemble_script = repo_root / "scripts/assemble.py"
    if assemble_script.is_file():
        res = subprocess.run(
            [sys.executable, str(assemble_script), "write", "--output-dir", str(dist_out)],
            cwd=repo_root,
            capture_output=True,
            text=True,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Failed to stage isolated bundle via assemble.py: {(res.stdout + res.stderr).strip()}")
        return dist_out / "portable"
    portable_fallback = dist_out / "portable"
    shutil.copytree(repo_root / "skills", portable_fallback / "skills")
    if (repo_root / "plugin.json").is_file():
        shutil.copy2(repo_root / "plugin.json", portable_fallback / "plugin.json")
    return portable_fallback


def _populate_workspace_from_task(
    t_doc: dict,
    task_file: Path,
    default_fixtures: Path,
    ws_dir: Path,
    *,
    allowed_root: Path | None = None,
) -> list[str]:
    """Copy either declared `inputs.files` or `context_dir`/default fixtures into `ws_dir` safely."""
    ctx_rel = t_doc.get("context_dir") or (t_doc.get("inputs") or {}).get("context_dir")
    if ctx_rel:
        ctx_path = Path(str(ctx_rel))
        if ctx_path.is_symlink():
            raise ValueError(f"Unsafe symlink context_dir in task '{t_doc.get('id')}': {ctx_rel}")
        if ctx_path.is_absolute():
            fixture_src = ctx_path.resolve()
        else:
            cand_from_root = (allowed_root.resolve() / ctx_path) if allowed_root is not None else None
            cand_from_task = task_file.parent / ctx_path
            raw_cand = cand_from_root if (cand_from_root is not None and cand_from_root.exists()) else cand_from_task
            if raw_cand.is_symlink():
                raise ValueError(f"Unsafe symlink context_dir in task '{t_doc.get('id')}': {ctx_rel}")
            fixture_src = raw_cand.resolve()
        if allowed_root is not None and not fixture_src.is_relative_to(allowed_root.resolve()):
            raise ValueError(f"context_dir escapes allowed root in task '{t_doc.get('id')}': {ctx_rel}")
    else:
        if default_fixtures.is_symlink():
            raise ValueError(f"Unsafe symlink fixtures directory: {default_fixtures}")
        fixture_src = default_fixtures.resolve() if default_fixtures.exists() else default_fixtures
        if allowed_root is not None and fixture_src.exists() and not fixture_src.is_relative_to(allowed_root.resolve()):
            raise ValueError(f"Default fixtures directory escapes allowed root: {fixture_src}")

    if fixture_src.exists():
        for sym_check in [fixture_src, *(fixture_src.rglob("*") if fixture_src.is_dir() else [])]:
            if sym_check.is_symlink():
                raise ValueError(f"Unsafe symlink inside fixture tree for task '{t_doc.get('id')}': {sym_check}")

    decl_files = (t_doc.get("inputs") or {}).get("files")
    copied_files: list[str] = []
    if isinstance(decl_files, list) and decl_files:
        ws_dir.mkdir(parents=True, exist_ok=True)
        ws_resolved = ws_dir.resolve()
        for f_item in decl_files:
            if isinstance(f_item, dict) and isinstance(f_item.get("path"), str):
                rel_p = f_item["path"]
                dst = (ws_dir / rel_p).resolve()
                if not dst.is_relative_to(ws_resolved):
                    raise ValueError(f"Unsafe fixture file path in task '{t_doc.get('id')}': {rel_p}")
                dst.parent.mkdir(parents=True, exist_ok=True)
                if "content" in f_item and f_item["content"] is not None:
                    dst.write_text(str(f_item["content"]), encoding="utf-8")
                    copied_files.append(rel_p)
                elif (fixture_src / rel_p).is_file():
                    src_f = (fixture_src / rel_p).resolve()
                    if not src_f.is_relative_to(fixture_src.resolve()):
                        raise ValueError(f"Fixture file escapes fixture_src in task '{t_doc.get('id')}': {rel_p}")
                    shutil.copy2(src_f, dst, follow_symlinks=False)
                    copied_files.append(rel_p)
            elif isinstance(f_item, str) and (fixture_src / f_item).is_file():
                dst = (ws_dir / f_item).resolve()
                if not dst.is_relative_to(ws_resolved):
                    raise ValueError(f"Unsafe fixture file path in task '{t_doc.get('id')}': {f_item}")
                src_f = (fixture_src / f_item).resolve()
                if not src_f.is_relative_to(fixture_src.resolve()):
                    raise ValueError(f"Fixture file escapes fixture_src in task '{t_doc.get('id')}': {f_item}")
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_f, dst, follow_symlinks=False)
                copied_files.append(f_item)
    elif fixture_src.is_dir():
        shutil.copytree(fixture_src, ws_dir, symlinks=False)
    else:
        ws_dir.mkdir(parents=True, exist_ok=True)
    return copied_files


def _resolve_external_host_run_dir(
    resolved_root: Path,
    skill: str,
    slug: str,
    output_dir: Path | None = None,
) -> Path:
    if output_dir is not None:
        ext_base = output_dir.resolve()
    else:
        repo_tag = hashlib.sha256(str(resolved_root).encode("utf-8")).hexdigest()[:12]
        ext_base = Path(tempfile.gettempdir()).resolve() / "nyssa-waza-host-runs" / repo_tag / skill
    if ext_base == resolved_root or ext_base.is_relative_to(resolved_root):
        raise ValueError(
            f"Host-agent candidate output_dir must reside outside repo_root to prevent ancestor contamination: {ext_base}"
        )
    cand_run_dir = ext_base / slug
    if cand_run_dir.exists():
        raise FileExistsError(f"External candidate run directory already exists: {cand_run_dir}")
    cand_run_dir.mkdir(parents=True)
    return cand_run_dir
