from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.fs.registry import RootRegistry
from app.fs.safety import safe_resolve
from app.history.store import HistoryStore


class UndoSkipped(BaseModel):
    rel_path: str
    reason: str


class UndoResponse(BaseModel):
    removed: list[str]
    skipped: list[UndoSkipped]


def create_history_router(
    history_store: HistoryStore,
    root_registry: RootRegistry,
) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/history", operation_id="listHistory", tags=["history"])
    async def list_history() -> list[object]:
        return [record.model_dump() for record in history_store.list()]

    @router.get(
        "/history/{history_id}",
        operation_id="getHistory",
        tags=["history"],
        response_model=None,
    )
    async def get_history(history_id: str) -> object | JSONResponse:
        record = history_store.get(history_id)
        if record is None:
            return JSONResponse(
                status_code=404,
                content={
                    "error": {
                        "code": "HISTORY_NOT_FOUND",
                        "message": "History record was not found",
                        "details": {"history_id": history_id},
                    }
                },
            )
        return record.model_dump()

    @router.post(
        "/history/{history_id}/undo",
        operation_id="undoHistory",
        tags=["history"],
        response_model=None,
    )
    async def undo_history(history_id: str) -> UndoResponse | JSONResponse:
        record = history_store.get(history_id)
        if record is None:
            return JSONResponse(
                status_code=404,
                content={
                    "error": {
                        "code": "HISTORY_NOT_FOUND",
                        "message": "History record was not found",
                        "details": {"history_id": history_id},
                    }
                },
            )
        if record.undone:
            return UndoResponse(removed=[], skipped=[
                UndoSkipped(rel_path=entry.rel_path, reason="already_undone")
                for entry in record.entries
            ])

        root = root_registry.get(record.root_id)
        if root is None:
            return JSONResponse(
                status_code=404,
                content={
                    "error": {
                        "code": "ROOT_NOT_FOUND",
                        "message": f"Library root '{record.root_id}' was not found",
                        "details": {"root_id": record.root_id},
                    }
                },
            )

        removed: list[str] = []
        skipped: list[UndoSkipped] = []
        entries = sorted(
            record.entries,
            key=lambda entry: (entry.rel_path.count("/"), len(entry.rel_path)),
            reverse=True,
        )
        for entry in entries:
            try:
                path = safe_resolve(Path(str(root.path)), entry.rel_path)
            except ValueError:
                skipped.append(
                    UndoSkipped(rel_path=entry.rel_path, reason="path_not_allowed")
                )
                continue

            if entry.type == "file":
                if not path.is_file() or path.is_symlink():
                    skipped.append(
                        UndoSkipped(rel_path=entry.rel_path, reason="file_missing")
                    )
                elif path.stat().st_size != 0:
                    skipped.append(
                        UndoSkipped(rel_path=entry.rel_path, reason="file_modified")
                    )
                else:
                    path.unlink()
                    removed.append(entry.rel_path)
            else:
                if not path.is_dir() or path.is_symlink():
                    skipped.append(
                        UndoSkipped(rel_path=entry.rel_path, reason="directory_missing")
                    )
                elif any(path.iterdir()):
                    skipped.append(
                        UndoSkipped(rel_path=entry.rel_path, reason="directory_not_empty")
                    )
                else:
                    path.rmdir()
                    removed.append(entry.rel_path)

        history_store.mark_undone(history_id)
        return UndoResponse(removed=removed, skipped=skipped)

    return router
