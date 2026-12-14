from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.settings_store import SettingsStore, UserSettings
from app.fs.plans import annotate_plan, apply_plan
from app.fs.registry import RootRegistry
from app.fs.safety import safe_resolve
from app.history.store import HistoryStore
from app.plans.builder import build_plan
from app.plans.models import PlanRequest
from app.plans.store import PlanStore


class PlanSummary(BaseModel):
    dirs_new: int
    files_new: int
    exists: int
    covered: int
    conflicts: int


class PlanResponse(BaseModel):
    plan_id: str
    expires_at: datetime
    root_id: str
    entries: list[dict[str, object]]
    tree: object
    summary: PlanSummary
    warnings: list[str]


class ApplyResponse(BaseModel):
    history_id: str
    created: list[str]
    skipped: list[str]


def create_settings_and_plans_router(
    settings_store: SettingsStore,
    root_registry: RootRegistry,
    plan_store: PlanStore,
    history_store: HistoryStore,
) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/settings", operation_id="getSettings", tags=["settings"])
    async def get_settings() -> UserSettings:
        return settings_store.get()

    @router.patch("/settings", operation_id="updateSettings", tags=["settings"])
    async def update_settings(updates: dict[str, object]) -> UserSettings:
        try:
            return settings_store.patch(updates)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post(
        "/plans",
        operation_id="createPlan",
        tags=["plans"],
        response_model=None,
    )
    async def create_plan(request: PlanRequest) -> PlanResponse | JSONResponse:
        root = root_registry.get(request.root_id)
        if root is None:
            return JSONResponse(
                status_code=404,
                content={
                    "error": {
                        "code": "ROOT_NOT_FOUND",
                        "message": f"Library root '{request.root_id}' was not found",
                        "details": {"root_id": request.root_id},
                    }
                },
            )

        if request.dest_subpath:
            try:
                safe_resolve(root.path, request.dest_subpath)
            except ValueError as exc:
                return JSONResponse(
                    status_code=400,
                    content={
                        "error": {
                            "code": "PATH_NOT_ALLOWED",
                            "message": str(exc),
                            "details": {"path": request.dest_subpath},
                        }
                    },
                )

        defaults = settings_store.get()
        options = defaults.model_dump()
        options.update(request.options)
        effective_request = request.model_copy(update={"options": options})
        plan = build_plan(effective_request)
        annotated = annotate_plan(root.path, plan)

        plan_id, stored = plan_store.create(request, plan)
        status_counts = {
            status: sum(entry.status == status for entry in annotated)
            for status in ("new", "exists", "covered", "conflict")
        }
        dirs_new = sum(
            entry.type == "dir" and entry.status == "new"
            for entry in annotated
        )
        files_new = sum(
            entry.type == "file" and entry.status == "new"
            for entry in annotated
        )
        return PlanResponse(
            plan_id=plan_id,
            expires_at=stored.expires_at,
            root_id=request.root_id,
            entries=[
                {"rel_path": entry.rel_path, "type": entry.type, "status": entry.status}
                for entry in annotated
            ],
            tree=plan.tree,
            summary=PlanSummary(
                dirs_new=dirs_new,
                files_new=files_new,
                exists=status_counts["exists"],
                covered=status_counts["covered"],
                conflicts=status_counts["conflict"],
            ),
            warnings=[],
        )

    @router.post("/plans/{plan_id}/apply", operation_id="applyPlan", tags=["plans"])
    async def apply_plan_endpoint(
        plan_id: str,
        skip_conflicts: bool = False,
    ) -> JSONResponse:
        stored = plan_store.get(plan_id)
        if stored is None:
            return JSONResponse(
                status_code=410,
                content={
                    "error": {
                        "code": "PLAN_EXPIRED",
                        "message": "Plan was not found or has expired",
                        "details": {"plan_id": plan_id},
                    }
                },
            )
        root = root_registry.get(stored.request.root_id)
        if root is None:
            return JSONResponse(
                status_code=404,
                content={
                    "error": {
                        "code": "ROOT_NOT_FOUND",
                        "message": f"Library root '{stored.request.root_id}' was not found",
                        "details": {"root_id": stored.request.root_id},
                    }
                },
            )

        annotated = annotate_plan(root.path, stored.plan)
        conflicts = [entry for entry in annotated if entry.status == "conflict"]
        if conflicts and not skip_conflicts:
            return JSONResponse(
                status_code=409,
                content={
                    "error": {
                        "code": "PLAN_CONFLICT",
                        "message": "The filesystem has conflicts with this plan",
                        "details": {
                            "rel_paths": [entry.rel_path for entry in conflicts],
                        },
                    }
                },
            )

        applicable = [
            entry for entry in annotated
            if entry.status != "conflict"
        ] if skip_conflicts else annotated
        result = apply_plan(
            root.path,
            applicable,
            skip_conflicts=skip_conflicts,
        )
        created_entries: list[tuple[str, Literal["dir", "file"]]] = []
        for entry in applicable:
            if entry.rel_path in result.created:
                entry_type = "dir" if entry.type == "dir" else "file"
                created_entries.append((entry.rel_path, entry_type))
        history = history_store.record(stored.request.root_id, created_entries)
        return JSONResponse(
            content=ApplyResponse(
                history_id=history.id,
                created=result.created,
                skipped=result.skipped + [
                    entry.rel_path for entry in conflicts
                ],
            ).model_dump(),
        )

    return router
