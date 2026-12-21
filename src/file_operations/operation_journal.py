"""Responsibility: Compute SHA-256 digests, enforce Three-Scope target boundaries, resolve collisions, and persist rollback journals.
Public interface:
+-- FileOperationStep
+-- OperationJournal
+-- load_journal(journal_dir)
+-- resolve_collision_target(source, destination)
+-- save_journal(journal_dir, journal)
+-- sha256_file(path)
`-- validate_root_boundaries(destinations)
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path


@dataclass(frozen=True)
class FileOperationStep:
    """Single source-to-destination record inside an OperationJournal."""

    source: str
    requested_destination: str
    resolved_destination: str
    action: str
    source_sha256: str
    status: str
    collision_renamed: bool = False
    backup_path: str = ""


@dataclass(frozen=True)
class OperationJournal:
    """Persisted batch journal stored under <active_root>/.temp/file-operations/<op_id>/."""

    op_id: str
    operation: str
    active_root: str
    created_at: str
    steps: tuple[FileOperationStep, ...]
    completed: bool


def sha256_file(path: Path) -> str:
    """Return hex SHA-256 digest of a file's raw bytes."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def validate_root_boundaries(
    destinations: Sequence[Path],
    *,
    active_root: Path,
    plugin_root: Path | None = None,
    is_vault_root: bool = False,
) -> list[str]:
    """Reject writes targeting plugin_root or .nyssa-ai/ inside vault_root."""
    errors: list[str] = []
    resolved_active = active_root.resolve()
    resolved_plugin = plugin_root.resolve() if plugin_root is not None else None

    for dst in destinations:
        resolved_dst = dst.resolve()
        if resolved_plugin is not None and _is_within(resolved_dst, resolved_plugin):
            errors.append(f"Refusing write into read-only plugin_root: '{resolved_dst}'.")
        if is_vault_root:
            try:
                rel = resolved_dst.relative_to(resolved_active)
                if ".nyssa-ai" in rel.parts:
                    errors.append(f"Refusing '.nyssa-ai/' write inside vault_root: '{resolved_dst}'.")
            except ValueError:
                if ".nyssa-ai" in resolved_dst.parts:
                    errors.append(f"Refusing '.nyssa-ai/' write during vault operation: '{resolved_dst}'.")
    return errors


def resolve_collision_target(source: Path, destination: Path) -> tuple[Path, str, bool]:
    """Resolve destination path against collisions: create, identical_skip, or -2/-3 suffix."""
    resolved_src = source.resolve()
    resolved_dst = destination.resolve()
    if not resolved_dst.exists():
        return resolved_dst, "create", False

    if resolved_dst.is_file() and resolved_src.is_file():
        if sha256_file(resolved_src) == sha256_file(resolved_dst):
            return resolved_dst, "identical_skip", False

    stem = resolved_dst.stem
    suffix = resolved_dst.suffix
    parent = resolved_dst.parent
    idx = 2
    while True:
        candidate = parent / f"{stem}-{idx}{suffix}"
        if not candidate.exists():
            return candidate, "collision_suffix", True
        if candidate.is_file() and resolved_src.is_file() and sha256_file(candidate) == sha256_file(resolved_src):
            return candidate, "identical_skip", True
        idx += 1


def save_journal(journal_dir: Path, journal: OperationJournal) -> Path:
    """Persist OperationJournal JSON under journal_dir/journal.json."""
    journal_dir.mkdir(parents=True, exist_ok=True)
    out = journal_dir / "journal.json"
    payload = {
        "op_id": journal.op_id,
        "operation": journal.operation,
        "active_root": journal.active_root,
        "created_at": journal.created_at,
        "completed": journal.completed,
        "steps": [asdict(s) for s in journal.steps],
    }
    out.write_bytes((json.dumps(payload, indent=2) + "\n").encode("utf-8"))
    return out


def load_journal(journal_dir: Path) -> OperationJournal:
    """Load OperationJournal from journal_dir/journal.json."""
    raw: object = json.loads((journal_dir / "journal.json").read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Invalid journal payload.")
    raw_steps = raw.get("steps")
    steps_list: list[FileOperationStep] = []
    if isinstance(raw_steps, list):
        for item in raw_steps:
            if isinstance(item, dict):
                steps_list.append(
                    FileOperationStep(
                        source=str(item["source"]),
                        requested_destination=str(item["requested_destination"]),
                        resolved_destination=str(item["resolved_destination"]),
                        action=str(item["action"]),
                        source_sha256=str(item["source_sha256"]),
                        status=str(item["status"]),
                        collision_renamed=bool(item.get("collision_renamed", False)),
                        backup_path=str(item.get("backup_path", "")),
                    )
                )
    return OperationJournal(
        op_id=str(raw["op_id"]),
        operation=str(raw["operation"]),
        active_root=str(raw["active_root"]),
        created_at=str(raw["created_at"]),
        steps=tuple(steps_list),
        completed=bool(raw.get("completed", False)),
    )
