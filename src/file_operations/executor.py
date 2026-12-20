"""Responsibility: Execute, resume, and roll back hash-verified batch file operations with .temp/ journals and link repair.
Public interface:
+-- BatchExecutionReport
+-- execute_file_operations()
+-- main(argv)
+-- resume_file_operations()
`-- rollback_file_operations()
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import uuid

from file_operations.link_repair import repair_markdown_links
from file_operations.operation_journal import (
    FileOperationStep,
    OperationJournal,
    load_journal,
    resolve_collision_target,
    save_journal,
    sha256_file,
    validate_root_boundaries,
)

_VALID_OPERATIONS = frozenset({"move", "copy", "rename", "import", "archive"})


@dataclass(frozen=True)
class BatchExecutionReport:
    """Outcome summary for batch file execution, resume, or rollback."""

    op_id: str
    operation: str
    passed: bool
    journal_path: str
    executed_count: int
    skipped_identical_count: int
    collision_renamed_count: int
    repaired_link_count: int
    errors: tuple[str, ...] = ()


def _journal_dir(active_root: Path, op_id: str) -> Path:
    return active_root.resolve() / ".temp" / "file-operations" / op_id


def _run_pending_steps(
    journal: OperationJournal,
    j_dir: Path,
    *,
    repair_links: bool,
    inject_fail_after: int | None = None,
) -> BatchExecutionReport:
    resolved_root = Path(journal.active_root).resolve()
    backups_dir = j_dir / "backups"
    backups_dir.mkdir(parents=True, exist_ok=True)
    is_destructive_source = journal.operation in {"move", "rename", "archive"}

    updated_steps = list(journal.steps)
    executed = 0
    skipped = 0
    renamed = sum(1 for s in updated_steps if s.collision_renamed)
    errors: list[str] = []
    completed_moves: dict[Path, Path] = {}

    for idx, step in enumerate(updated_steps):
        src_path = Path(step.source)
        dst_path = Path(step.resolved_destination)

        if step.status == "verified":
            completed_moves[src_path] = dst_path
            continue
        if step.action == "identical_skip":
            if is_destructive_source and src_path.is_file() and src_path != dst_path:
                backup_target = backups_dir / f"{idx}-{src_path.name}"
                shutil.copy2(src_path, backup_target)
                src_path.unlink()
                updated_steps[idx] = FileOperationStep(
                    source=step.source,
                    requested_destination=step.requested_destination,
                    resolved_destination=step.resolved_destination,
                    action=step.action,
                    source_sha256=step.source_sha256,
                    status="verified",
                    collision_renamed=step.collision_renamed,
                    backup_path=str(backup_target),
                )
            else:
                updated_steps[idx] = FileOperationStep(
                    source=step.source,
                    requested_destination=step.requested_destination,
                    resolved_destination=step.resolved_destination,
                    action=step.action,
                    source_sha256=step.source_sha256,
                    status="verified",
                    collision_renamed=step.collision_renamed,
                    backup_path=step.backup_path,
                )
            skipped += 1
            continue

        if inject_fail_after is not None and executed >= inject_fail_after:
            errors.append(f"Injected interruption after {executed} step(s).")
            break

        if not src_path.is_file():
            if dst_path.is_file() and sha256_file(dst_path) == step.source_sha256:
                updated_steps[idx] = FileOperationStep(
                    source=step.source,
                    requested_destination=step.requested_destination,
                    resolved_destination=step.resolved_destination,
                    action=step.action,
                    source_sha256=step.source_sha256,
                    status="verified",
                    collision_renamed=step.collision_renamed,
                    backup_path=step.backup_path,
                )
                skipped += 1
                completed_moves[src_path] = dst_path
                continue
            errors.append(f"Missing source file '{src_path}'.")
            break

        backup_target = backups_dir / f"{idx}-{src_path.name}"
        shutil.copy2(src_path, backup_target)
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dst_path)

        if sha256_file(dst_path) != step.source_sha256:
            if dst_path.exists():
                dst_path.unlink()
            errors.append(f"SHA-256 mismatch writing '{dst_path}'; source retained.")
            break

        if is_destructive_source and src_path != dst_path:
            src_path.unlink()

        executed += 1
        completed_moves[src_path] = dst_path
        updated_steps[idx] = FileOperationStep(
            source=step.source,
            requested_destination=step.requested_destination,
            resolved_destination=step.resolved_destination,
            action=step.action,
            source_sha256=step.source_sha256,
            status="verified",
            collision_renamed=step.collision_renamed,
            backup_path=str(backup_target),
        )

    all_done = not errors and all(s.status == "verified" for s in updated_steps)
    repaired_links = 0
    if all_done and repair_links and completed_moves:
        link_rep = repair_markdown_links(
            resolved_root,
            completed_moves,
            is_copy=(journal.operation in {"copy", "import"}),
            dry_run=False,
        )
        repaired_links = len(link_rep.rewrites)

    new_journal = OperationJournal(
        op_id=journal.op_id,
        operation=journal.operation,
        active_root=journal.active_root,
        created_at=journal.created_at,
        steps=tuple(updated_steps),
        completed=all_done,
    )
    j_path = save_journal(j_dir, new_journal)
    return BatchExecutionReport(
        op_id=journal.op_id,
        operation=journal.operation,
        passed=all_done,
        journal_path=str(j_path),
        executed_count=executed,
        skipped_identical_count=skipped,
        collision_renamed_count=renamed,
        repaired_link_count=repaired_links,
        errors=tuple(errors),
    )


def execute_file_operations(
    *,
    operation: str,
    pairs: Sequence[tuple[Path, Path]],
    active_root: Path,
    plugin_root: Path | None = None,
    is_vault_root: bool = False,
    op_id: str | None = None,
    repair_links: bool = True,
    dry_run: bool = False,
    inject_fail_after: int | None = None,
) -> BatchExecutionReport:
    """Plan and execute hash-verified batch file moves, copies, renames, imports, or archives."""
    active_op = operation.strip().lower()
    run_id = op_id or f"op-{uuid.uuid4().hex[:10]}"
    resolved_root = active_root.resolve()
    j_dir = _journal_dir(resolved_root, run_id)

    if active_op not in _VALID_OPERATIONS:
        return BatchExecutionReport(run_id, active_op, False, "", 0, 0, 0, 0, (f"Unsupported operation '{operation}'.",))

    boundary_errors = validate_root_boundaries(
        [dst for _, dst in pairs],
        active_root=resolved_root,
        plugin_root=plugin_root,
        is_vault_root=is_vault_root,
    )
    if boundary_errors:
        return BatchExecutionReport(run_id, active_op, False, "", 0, 0, 0, 0, tuple(boundary_errors))

    steps: list[FileOperationStep] = []
    for src, req_dst in pairs:
        r_src = src.resolve()
        if not r_src.is_file():
            return BatchExecutionReport(run_id, active_op, False, "", 0, 0, 0, 0, (f"Source not found: '{r_src}'.",))
        resolved_dst, disposition, was_renamed = resolve_collision_target(r_src, req_dst)
        steps.append(
            FileOperationStep(
                source=str(r_src),
                requested_destination=str(req_dst.resolve()),
                resolved_destination=str(resolved_dst),
                action=disposition,
                source_sha256=sha256_file(r_src),
                status="planned",
                collision_renamed=was_renamed,
            )
        )

    journal = OperationJournal(
        op_id=run_id,
        operation=active_op,
        active_root=str(resolved_root),
        created_at=datetime.now(timezone.utc).isoformat(),
        steps=tuple(steps),
        completed=False,
    )
    if dry_run:
        renamed_cnt = sum(1 for s in steps if s.collision_renamed)
        skipped_cnt = sum(1 for s in steps if s.action == "identical_skip")
        return BatchExecutionReport(run_id, active_op, True, "", 0, skipped_cnt, renamed_cnt, 0, ())

    save_journal(j_dir, journal)
    return _run_pending_steps(journal, j_dir, repair_links=repair_links, inject_fail_after=inject_fail_after)


def resume_file_operations(*, active_root: Path, op_id: str, repair_links: bool = True) -> BatchExecutionReport:
    """Resume an interrupted batch file operation using its .temp/ journal."""
    j_dir = _journal_dir(active_root.resolve(), op_id)
    journal = load_journal(j_dir)
    return _run_pending_steps(journal, j_dir, repair_links=repair_links, inject_fail_after=None)


def rollback_file_operations(*, active_root: Path, op_id: str) -> BatchExecutionReport:
    """Roll back verified steps of a batch operation from .temp/ staged backup copies."""
    resolved_root = active_root.resolve()
    j_dir = _journal_dir(resolved_root, op_id)
    journal = load_journal(j_dir)
    is_destructive_source = journal.operation in {"move", "rename", "archive"}
    restored = 0
    reverse_moves: dict[Path, Path] = {}

    for step in reversed(journal.steps):
        if step.status != "verified":
            continue
        src_path = Path(step.source)
        dst_path = Path(step.resolved_destination)
        b_path = Path(step.backup_path) if step.backup_path else None

        if is_destructive_source and b_path is not None and b_path.is_file():
            src_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(b_path, src_path)
        if step.action != "identical_skip" and dst_path.is_file() and dst_path != src_path:
            dst_path.unlink()
        if is_destructive_source:
            reverse_moves[dst_path] = src_path
        restored += 1

    repaired = 0
    if reverse_moves:
        rep = repair_markdown_links(resolved_root, reverse_moves, is_copy=False, dry_run=False)
        repaired = len(rep.rewrites)

    return BatchExecutionReport(
        op_id=op_id,
        operation="rollback",
        passed=True,
        journal_path=str(j_dir / "journal.json"),
        executed_count=restored,
        skipped_identical_count=0,
        collision_renamed_count=0,
        repaired_link_count=repaired,
        errors=(),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for plan, execute, resume, and rollback file operations."""
    parser = argparse.ArgumentParser(description="Transactional hash-verified file operations and link repair.")
    parser.add_argument("subcommand", choices=("plan", "execute", "resume", "rollback"))
    parser.add_argument("--operation", default="move")
    parser.add_argument("--active-root", type=Path, default=Path.cwd())
    parser.add_argument("--plugin-root", type=Path, default=None)
    parser.add_argument("--vault-root", action="store_true")
    parser.add_argument("--op-id", default=None)
    parser.add_argument("--pair", action="append", default=[], help="SOURCE::DESTINATION pair")
    parser.add_argument("--no-link-repair", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.subcommand in {"plan", "execute"}:
        parsed_pairs: list[tuple[Path, Path]] = []
        for raw_pair in args.pair:
            if "::" not in raw_pair:
                raise SystemExit(f"Invalid --pair '{raw_pair}' (expected SOURCE::DESTINATION).")
            left, right = raw_pair.split("::", 1)
            parsed_pairs.append((Path(left), Path(right)))
        report = execute_file_operations(
            operation=args.operation,
            pairs=parsed_pairs,
            active_root=args.active_root,
            plugin_root=args.plugin_root,
            is_vault_root=args.vault_root,
            op_id=args.op_id,
            repair_links=not args.no_link_repair,
            dry_run=(args.subcommand == "plan"),
        )
    elif args.subcommand == "resume":
        if not args.op_id:
            raise SystemExit("--op-id is required for resume.")
        report = resume_file_operations(active_root=args.active_root, op_id=args.op_id, repair_links=not args.no_link_repair)
    else:
        if not args.op_id:
            raise SystemExit("--op-id is required for rollback.")
        report = rollback_file_operations(active_root=args.active_root, op_id=args.op_id)

    print(json.dumps(asdict(report), indent=2))
    return 0 if report.passed else 1
