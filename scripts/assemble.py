"""Assemble root harness-adapter manifests and stage packaged host bundles."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / ".temp" / "dist"
BEGIN = "<!-- agent-skills:file-management:begin -->"
END = "<!-- agent-skills:file-management:end -->"
CORE = ROOT / "skills" / "manage-file-operations" / "references" / "foundation-file-management.md"
TESSL_RULE = ROOT / "rules" / "nyssa-baseline.md"
VOICE_RULE = ROOT / "rules" / "writing-voice.md"
VOICE_BEGIN = "<!-- agent-skills:writing-voice:begin -->"
VOICE_END = "<!-- agent-skills:writing-voice:end -->"
HERMES_ADAPTER = ROOT / "harness-adapters" / "hermes" / "plugin.py"
FILE_RULE_FRONTMATTER = (
    "---\n"
    "trigger: always_on\n"
    "description: Universal NyssaAI Three-Scope storage, kebab-case naming, .temp/ scratch, Ubiquitous Language, writing hygiene, and peer-plugin routing baseline.\n"
    "---\n\n"
)
VOICE_RULE_FRONTMATTER = (
    "---\n"
    "trigger: always_on\n"
    "description: Apply the user's applicable writing voice.\n"
    "---\n\n"
)
EXCLUDED_SKILL_PARTS = frozenset({"__pycache__", ".pytest_cache", ".nyssa-ai", ".temp"})
FORBIDDEN_REPO_TREES = frozenset({".agents", ".hermes", "artifacts"})


def _encode_json(value: object) -> bytes:
    return (json.dumps(value, indent=2) + "\n").encode("utf-8")


def canonical_hash_content(content: bytes) -> bytes:
    """Make generated source hashes independent of platform line endings."""
    return content.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def strip_frontmatter(text: str) -> str:
    """Strip leading YAML frontmatter when projecting rules into startup blocks."""
    match = re.match(r"\A---\r?\n.*?\r?\n---\r?\n*", text, re.S)
    return text[match.end():].strip() if match else text.strip()


def file_management_rule() -> str:
    return FILE_RULE_FRONTMATTER + strip_frontmatter(CORE.read_text(encoding="utf-8")) + "\n"


def startup_text() -> str:
    core = strip_frontmatter(CORE.read_text(encoding="utf-8"))
    voice = strip_frontmatter(VOICE_RULE.read_text(encoding="utf-8"))
    return f"{BEGIN}\n{core}\n{END}\n\n{VOICE_BEGIN}\n{voice}\n{VOICE_END}"


def anchored_agents() -> str:
    original = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    for begin, end, source in ((BEGIN, END, CORE), (VOICE_BEGIN, VOICE_END, VOICE_RULE)):
        body = strip_frontmatter(source.read_text(encoding="utf-8"))
        block = f"{begin}\n{body}\n{end}"
        if begin in original or end in original:
            if original.count(begin) != 1 or original.count(end) != 1 or original.index(begin) > original.index(end):
                raise ValueError("AGENTS.md has an invalid managed foundation block")
            start = original.index(begin)
            stop = original.index(end) + len(end)
            original = original[:start] + block + original[stop:]
        else:
            original = original.rstrip() + "\n\n" + block + "\n"
    return original


def skill_files() -> dict[str, bytes]:
    output: dict[str, bytes] = {}
    for folder in ("skills", "src"):
        base = ROOT / folder
        if not base.exists():
            continue
        for source in sorted(base.rglob("*")):
            if not source.is_file():
                continue
            relative = source.relative_to(ROOT)
            if any(part in EXCLUDED_SKILL_PARTS or part.endswith(".egg-info") for part in relative.parts) or source.suffix == ".pyc":
                continue
            output[relative.as_posix()] = source.read_bytes()
    return output


def source_hash(files: dict[str, bytes]) -> str:
    digest = hashlib.sha256()
    for name in sorted(files):
        content = canonical_hash_content(files[name])
        digest.update(name.encode("utf-8") + b"\0" + content + b"\0")
    return digest.hexdigest()


def antigravity_hooks(identity: dict[str, object]) -> dict[str, object]:
    return {
        str(identity["name"]): {
            "SessionStart": [
                {
                    "type": "command",
                    "command": 'python "./hooks/session-start.py"',
                    "timeout": 60,
                }
            ]
        }
    }


def root_harness_manifests() -> dict[str, bytes]:
    identity = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    claude = {
        "name": identity["name"],
        "version": identity["version"],
        "description": identity["description"],
        "author": identity["author"],
        "homepage": identity["homepage"],
        "repository": identity["repository"],
        "license": identity["license"],
        "keywords": identity["keywords"],
    }
    codex = {
        "name": identity["name"],
        "version": identity["version"],
        "description": identity["description"],
        "author": identity["author"],
        "homepage": identity["homepage"],
        "repository": identity["repository"],
        "license": identity["license"],
        "keywords": identity["keywords"],
        "skills": "./skills/",
        "interface": {
            "displayName": "NyssaAI Agent Skills",
            "shortDescription": "Foundational skills and conventions for AI agents",
            "longDescription": (
                "Foundational skills and conventions for how Jeremy and NyssaAI's "
                "AI agents organize information, manage files, and carry out work."
            ),
            "developerName": "NyssaAI",
            "category": "Productivity",
            "capabilities": ["Interactive", "Read", "Write"],
            "websiteURL": "https://github.com/NyssaAI/agent-skills",
            "defaultPrompt": ["Organize my PARA vault", "File these notes into PARA"],
        },
    }
    cursor = {
        "name": identity["name"],
        "version": identity["version"],
        "description": identity["description"],
        "author": identity["author"],
        "homepage": identity["homepage"],
        "repository": identity["repository"],
        "license": identity["license"],
        "keywords": identity["keywords"],
    }
    tessl = {
        "name": f"nyssa-ai/{identity['name']}",
        "version": identity["version"],
        "description": identity["description"],
        "private": True,
        "skills": "./skills",
        "rules": "./rules",
    }
    gemini = {
        "name": identity["name"],
        "version": identity["version"],
        "description": identity["description"],
    }
    return {
        ".claude-plugin/plugin.json": _encode_json(claude),
        ".codex-plugin/plugin.json": _encode_json(codex),
        ".cursor-plugin/plugin.json": _encode_json(cursor),
        ".tessl-plugin/plugin.json": _encode_json(tessl),
        "gemini-extension.json": _encode_json(gemini),
        "hooks.json": _encode_json(antigravity_hooks(identity)),
    }


def portable_expected_files() -> dict[str, bytes]:
    identity = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    manifests = root_harness_manifests()
    output: dict[str, bytes] = {
        "plugin.json": (ROOT / "plugin.json").read_bytes(),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
        **manifests,
        "hooks/hooks.json": (ROOT / "hooks" / "hooks.json").read_bytes(),
        "hooks/session-start.py": (ROOT / "hooks" / "session-start.py").read_bytes(),
        "hooks/otel-turn-exporter.py": (ROOT / "hooks" / "otel-turn-exporter.py").read_bytes(),
        "rules/nyssa-baseline.md": file_management_rule().encode("utf-8"),
        "rules/writing-voice.md": VOICE_RULE.read_bytes(),
    }
    output.update(skill_files())
    output["assembly.json"] = _encode_json({
        "format": "portable-plugin",
        "source": "scripts/assemble.py",
        "source_sha256": source_hash(output),
        "version": identity["version"],
    })
    return output


def expected_files() -> dict[str, bytes]:
    identity = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    manifest = {
        "$schema": "https://antigravity.google/schemas/v1/plugin.json",
        "name": identity["name"],
        "version": identity["version"],
        "description": identity["description"],
        "author": identity["author"],
        "homepage": identity["homepage"],
        "repository": identity["repository"],
    }
    output: dict[str, bytes] = {
        "plugin.json": _encode_json(manifest),
        "hooks.json": _encode_json(antigravity_hooks(identity)),
        "hooks/session-start.py": (ROOT / "hooks" / "session-start.py").read_bytes(),
        "hooks/otel-turn-exporter.py": (ROOT / "hooks" / "otel-turn-exporter.py").read_bytes(),
        "rules/nyssa-baseline.md": file_management_rule().encode("utf-8"),
        "rules/writing-voice.md": VOICE_RULE.read_bytes(),
    }
    output.update(skill_files())
    output["assembly.json"] = _encode_json({
        "format": "antigravity-plugin",
        "source": "scripts/assemble.py",
        "source_sha256": source_hash(output),
        "version": identity["version"],
    })
    return output


def hermes_expected_files() -> dict[str, bytes]:
    identity = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    manifest = (
        f"name: {json.dumps(identity['name'])}\n"
        f"version: {json.dumps(identity['version'])}\n"
        f"description: {json.dumps(identity['description'])}\n"
    )
    output: dict[str, bytes] = {
        "plugin.yaml": manifest.encode("utf-8"),
        "__init__.py": HERMES_ADAPTER.read_bytes(),
        "rules/nyssa-baseline.md": file_management_rule().encode("utf-8"),
        "rules/writing-voice.md": VOICE_RULE.read_bytes(),
        "skills/manage-file-operations/references/foundation-file-management.md": CORE.read_bytes(),
    }
    output.update(skill_files())
    output["assembly.json"] = _encode_json({
        "format": "hermes-plugin",
        "source": "scripts/assemble.py",
        "source_sha256": source_hash(output),
        "version": identity["version"],
    })
    return output


def build_packages() -> dict[str, tuple[str, dict[str, bytes]]]:
    return {
        "portable": ("portable-plugin", portable_expected_files()),
        "antigravity": ("antigravity-plugin", expected_files()),
        "hermes": ("hermes-plugin", hermes_expected_files()),
    }


def current_files(destination: Path) -> dict[str, bytes]:
    if not destination.exists():
        return {}
    return {
        p.relative_to(destination).as_posix(): p.read_bytes()
        for p in destination.rglob("*")
        if p.is_file()
    }


def validate_output_dir(output_dir: Path) -> Path:
    if output_dir.is_symlink():
        raise ValueError(f"Unsafe symlink output directory: {output_dir}")
    resolved = output_dir.resolve()
    repo_resolved = ROOT.resolve()
    if resolved == repo_resolved:
        raise ValueError(f"Refusing to stage bundles directly into repo_root: {output_dir}")
    if resolved.is_relative_to(repo_resolved):
        rel_parts = resolved.relative_to(repo_resolved).parts
        if rel_parts and rel_parts[0] in FORBIDDEN_REPO_TREES:
            raise ValueError(f"Forbidden self-loaded host tree inside repo_root: {output_dir}")
        if not rel_parts or rel_parts[0] != ".temp":
            raise ValueError(f"In-repo bundle staging must live under <repo_root>/.temp/: {output_dir}")
    return resolved


def ensure_owned_destination(destination: Path, package_format: str) -> None:
    if destination.is_symlink():
        raise ValueError(f"Unsafe package destination: {destination}")
    if destination.exists():
        marker = destination / "assembly.json"
        if not marker.is_file() or json.loads(marker.read_text(encoding="utf-8")).get("format") != package_format:
            raise ValueError(f"Refusing to replace unowned destination: {destination}")


def write_package(destination: Path, package: dict[str, bytes]) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for name, content in package.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


ARCHIVE_WARN_BYTES = 5 * 1024 * 1024
ARCHIVE_MAX_BYTES = 25 * 1024 * 1024


def build_deterministic_tgz(files: dict[str, bytes]) -> bytes:
    """Create byte-reproducible .tgz archive (mtime=0, uid/gid=0, sorted PAX entries)."""
    raw_buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=raw_buf, mtime=0) as gz:
        with tarfile.open(mode="w", fileobj=gz, format=tarfile.PAX_FORMAT) as tf:
            for rel_name in sorted(files):
                payload = files[rel_name]
                info = tarfile.TarInfo(name=rel_name)
                info.size = len(payload)
                info.mtime = 0
                info.uid = 0
                info.gid = 0
                info.uname = ""
                info.gname = ""
                info.mode = 0o755 if rel_name.endswith((".sh", ".bash", ".zsh")) else 0o644
                tf.addfile(info, io.BytesIO(payload))
    return raw_buf.getvalue()


def build_deterministic_zip(files: dict[str, bytes]) -> bytes:
    """Create byte-reproducible .zip archive (fixed 1980-01-01 timestamp, sorted entries)."""
    raw_buf = io.BytesIO()
    with zipfile.ZipFile(raw_buf, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel_name in sorted(files):
            zi = zipfile.ZipInfo(filename=rel_name, date_time=(1980, 1, 1, 0, 0, 0))
            zi.create_system = 3
            zi.compress_type = zipfile.ZIP_DEFLATED
            perm = 0o755 if rel_name.endswith((".sh", ".bash", ".zsh")) else 0o644
            zi.external_attr = (perm & 0xFFFF) << 16
            zf.writestr(zi, files[rel_name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return raw_buf.getvalue()


def check_release_readiness(
    manifests: dict[str, bytes],
    packages: dict[str, tuple[str, dict[str, bytes]]],
) -> dict[str, list[str]]:
    """Verify manifest parity, scripts/validate.py, CHANGELOG ## X.Y.Z, bundle size, and git tag parity."""
    identity = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    version = str(identity.get("version", "")).strip()
    errors: list[str] = []
    warnings: list[str] = []

    for rel, expected in manifests.items():
        on_disk = ROOT / rel
        if not on_disk.is_file() or canonical_hash_content(on_disk.read_bytes()) != canonical_hash_content(expected):
            errors.append(f"Stale or missing generated manifest '{rel}'; run 'python scripts/assemble.py write'.")

    val_script = ROOT / "scripts" / "validate.py"
    if val_script.is_file():
        spec = importlib.util.spec_from_file_location("agent_skills_validate_release_gate", val_script)
        if spec is not None and spec.loader is not None:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            for finding in mod.validate(ROOT):
                errors.append(f"Validation failure: {finding}")

    changelog_path = ROOT / "CHANGELOG.md"
    if not changelog_path.is_file():
        errors.append("Missing 'CHANGELOG.md' required for release.")
    else:
        cl_text = changelog_path.read_text(encoding="utf-8-sig")
        sec_match = re.search(
            rf"^##\s+\[?v?{re.escape(version)}\]?(?:\s|$|-)(.*?)(?=^##\s+|\Z)",
            cl_text,
            flags=re.M | re.S,
        )
        if not sec_match:
            errors.append(f"CHANGELOG.md lacks a release heading '## {version}' matching plugin.json version '{version}'.")
        elif not sec_match.group(1).strip():
            errors.append(f"CHANGELOG.md section '## {version}' is empty.")

    for bname, (_, bfiles) in packages.items():
        total_bytes = sum(len(v) for v in bfiles.values())
        if total_bytes > ARCHIVE_MAX_BYTES:
            errors.append(f"Bundle '{bname}' uncompressed size ({total_bytes} bytes) exceeds 25 MiB ceiling.")
        elif total_bytes > ARCHIVE_WARN_BYTES:
            warnings.append(f"Bundle '{bname}' uncompressed size ({total_bytes} bytes) exceeds 5 MiB advisory budget.")

    git_bin = shutil.which("git")
    if git_bin is not None and (ROOT / ".git").exists():
        tag_name = f"v{version}"
        tag_res = subprocess.run(
            [git_bin, "rev-parse", "-q", "--verify", f"refs/tags/{tag_name}^{{commit}}"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if tag_res.returncode == 0 and tag_res.stdout.strip():
            tag_commit = tag_res.stdout.strip()
            head_res = subprocess.run([git_bin, "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False)
            head_commit = head_res.stdout.strip() if head_res.returncode == 0 else ""
            dirty_res = subprocess.run(
                [git_bin, "status", "--porcelain", "--untracked-files=no"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            is_dirty = bool(dirty_res.stdout.strip()) if dirty_res.returncode == 0 else False
            if head_commit and tag_commit != head_commit:
                errors.append(f"Duplicate release version '{tag_name}': git tag points to {tag_commit[:12]} (HEAD is {head_commit[:12]}).")
            elif is_dirty:
                errors.append(f"Duplicate release version '{tag_name}': git tag already exists and working tree is dirty.")

    return {"errors": errors, "warnings": warnings}


def pack_bundles(
    output_dir: Path,
    *,
    release_check: bool = False,
) -> dict[str, object]:
    """Pack deterministic .tgz and .zip archives under .temp/dist/archives/."""
    identity = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    plugin_slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", str(identity["name"])).strip("-.")
    version = re.sub(r"[^a-zA-Z0-9._+-]+", "-", str(identity["version"]).strip()).strip("-.")
    manifests = root_harness_manifests()
    packages = build_packages()
    readiness = check_release_readiness(manifests, packages) if release_check else {"errors": [], "warnings": []}

    archive_dir = validate_output_dir(output_dir)
    archive_dir.mkdir(parents=True, exist_ok=True)
    packed_reports: list[dict[str, object]] = []
    for bname, (fmt_name, bfiles) in packages.items():
        stem = f"{plugin_slug}-{version}-{bname}"
        archives_written: list[dict[str, object]] = []
        for kind, builder in (("tgz", build_deterministic_tgz), ("zip", build_deterministic_zip)):
            dest_file = archive_dir / f"{stem}.{kind}"
            payload = builder(bfiles)
            dest_file.write_bytes(payload)
            archives_written.append(
                {
                    "format": kind,
                    "path": dest_file.as_posix(),
                    "size_bytes": len(payload),
                    "sha256": hashlib.sha256(payload).hexdigest(),
                }
            )
        packed_reports.append(
            {
                "bundle": bname,
                "format": fmt_name,
                "file_count": len(bfiles),
                "uncompressed_bytes": sum(len(v) for v in bfiles.values()),
                "archives": archives_written,
            }
        )
    return {
        "passed": not readiness["errors"],
        "name": identity["name"],
        "version": version,
        "release_check": release_check,
        "bundles": packed_reports,
        "warnings": readiness["warnings"],
        "errors": readiness["errors"],
    }


def assemble(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("write", "check", "pack"))
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory for staged host bundles or release archives.",
    )
    parser.add_argument(
        "--release-check",
        action="store_true",
        help="Run pre-release validation, CHANGELOG, bloat, and git tag parity checks when packing.",
    )
    args = parser.parse_args(argv)
    if args.mode == "pack":
        pack_dir = args.output_dir or (DEFAULT_OUTPUT_DIR / "archives")
        report = pack_bundles(pack_dir, release_check=args.release_check)
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] else 1
    explicit_output_dir = args.output_dir is not None
    output_dir = validate_output_dir(args.output_dir or DEFAULT_OUTPUT_DIR)

    target_rule = file_management_rule()
    manifests = root_harness_manifests()
    packages = build_packages()

    if args.mode == "check":
        errors: list[str] = []
        for forbidden in FORBIDDEN_REPO_TREES:
            if (ROOT / forbidden).exists():
                errors.append(f"Forbidden directory present in repo_root: {forbidden}/")
        agents_lines = [ln for ln in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines() if ln.strip()]
        if len(agents_lines) > 5:
            errors.append(f"AGENTS.md has {len(agents_lines)} non-empty lines (max 5 static pointer lines)")
        if not TESSL_RULE.is_file() or canonical_hash_content(TESSL_RULE.read_bytes()) != canonical_hash_content(target_rule.encode("utf-8")):
            errors.append("rules/nyssa-baseline.md differs from canonical core")
        if not VOICE_RULE.is_file() or not VOICE_RULE.read_text(encoding="utf-8").replace("\r\n", "\n").startswith(VOICE_RULE_FRONTMATTER):
            errors.append("Writing voice rule lacks canonical always_on frontmatter")
        for rel_manifest, expected_bytes in manifests.items():
            manifest_path = ROOT / rel_manifest
            if not manifest_path.is_file() or canonical_hash_content(manifest_path.read_bytes()) != canonical_hash_content(expected_bytes):
                errors.append(f"Harness manifest differs from canonical plugin.json: {rel_manifest}")
        if explicit_output_dir or output_dir.exists():
            for bundle_name, (_, expected) in packages.items():
                destination = output_dir / bundle_name
                current = current_files(destination)
                normalized_current = {k: canonical_hash_content(v) for k, v in current.items()}
                normalized_expected = {k: canonical_hash_content(v) for k, v in expected.items()}
                if normalized_current != normalized_expected:
                    missing = sorted(normalized_expected.keys() - normalized_current.keys())
                    extra = sorted(normalized_current.keys() - normalized_expected.keys())
                    changed = sorted(
                        name for name in normalized_expected.keys() & normalized_current.keys()
                        if normalized_expected[name] != normalized_current[name]
                    )
                    errors.append(
                        f"{bundle_name} bundle differs: missing={missing}, extra={extra}, changed={changed}"
                    )
        for error in errors:
            print(error, file=sys.stderr)
        if not errors:
            counts = ", ".join(f"{len(files)} {name}" for name, (_, files) in packages.items())
            print(f"Startup, harness manifests, Tessl rule, and staged bundles ({counts}) match canonical source")
        return 1 if errors else 0

    for rel_manifest, expected_bytes in manifests.items():
        manifest_path = ROOT / rel_manifest
        if manifest_path.is_symlink() or not manifest_path.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError(f"Unsafe manifest destination: {manifest_path}")
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_bytes(expected_bytes)

    if not TESSL_RULE.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError(f"Unsafe rule destination: {TESSL_RULE}")
    TESSL_RULE.parent.mkdir(parents=True, exist_ok=True)
    TESSL_RULE.write_text(target_rule, encoding="utf-8")

    output_dir.mkdir(parents=True, exist_ok=True)
    for bundle_name, (package_format, expected) in packages.items():
        destination = output_dir / bundle_name
        ensure_owned_destination(destination, package_format)
        write_package(destination, expected)

    counts = ", ".join(f"{len(files)} {name}" for name, (_, files) in packages.items())
    print(f"Wrote startup foundation, harness manifests, Tessl rule, and staged bundles ({counts}) to {output_dir}")
    return 0


def main() -> int:
    return assemble()


if __name__ == "__main__":
    raise SystemExit(main())
