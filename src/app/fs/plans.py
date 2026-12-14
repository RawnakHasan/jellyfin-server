import logging
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.fs.safety import safe_resolve
from app.plans.models import Plan, PlanEntry

logger = logging.getLogger("app.fs")


class AnnotatedEntry(BaseModel):
    rel_path: str
    type: Literal["dir", "file"]
    status: Literal["new", "exists", "covered", "conflict"]


class ApplyResult(BaseModel):
    created: list[str]
    skipped: list[str]


def _entry_status(root: Path, entry: PlanEntry) -> Literal["new", "exists", "covered", "conflict"]:
    try:
        path = safe_resolve(root, entry.rel_path)
    except ValueError:
        return "conflict"
    if path.exists() or path.is_symlink():
        if entry.type == "dir":
            return "exists" if path.is_dir() and not path.is_symlink() else "conflict"
        if path.is_file():
            if path.suffix.lower() in {".mkv", ".mp4", ".avi", ".mov", ".m4v", ".ts", ".webm"}:
                return "covered"
            if path.stat().st_size == 0:
                return "exists"
            return "covered"
        return "conflict"
    return "new"


def annotate_plan(root: Path, plan: Plan) -> list[AnnotatedEntry]:
    return [
        AnnotatedEntry(
            rel_path=entry.rel_path,
            type=entry.type,
            status=_entry_status(root, entry),
        )
        for entry in plan.entries
    ]


def prevalidate(root: Path, entries: list[AnnotatedEntry]) -> None:
    for entry in entries:
        if entry.status == "conflict":
            raise FileExistsError(entry.rel_path)


def apply_plan(
    root: Path,
    entries: list[AnnotatedEntry],
    *,
    dir_mode: int = 0o755,
    file_mode: int = 0o644,
    group: int | None = None,
    skip_conflicts: bool = False,
) -> ApplyResult:
    if not skip_conflicts:
        prevalidate(root, entries)
    created: list[str] = []
    skipped: list[str] = []

    for entry in entries:
        try:
            path = safe_resolve(root, entry.rel_path)
        except ValueError as exc:
            raise PermissionError(str(exc)) from exc

        if entry.status in {"exists", "covered"}:
            skipped.append(entry.rel_path)
            continue
        if entry.status != "new":
            skipped.append(entry.rel_path)
            continue

        try:
            if entry.type == "dir":
                path.mkdir(mode=dir_mode, exist_ok=True)
                if group is not None:
                    os.chown(path, -1, group)
            else:
                path.parent.mkdir(parents=True, exist_ok=True, mode=dir_mode)
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, file_mode)
                os.close(fd)
                if group is not None:
                    os.chown(path, -1, group)
        except Exception as exc:
            logger.error(
                "Filesystem mutation failed",
                extra={"path": str(path), "type": entry.type, "error": str(exc)},
            )
            raise

        created.append(entry.rel_path)
        logger.info(
            "Filesystem mutation created",
            extra={"path": str(path), "type": entry.type},
        )

    return ApplyResult(created=created, skipped=skipped)
