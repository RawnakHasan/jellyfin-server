import re
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.core.config import LibraryRoot
from app.fs.registry import RootRegistry
from app.fs.safety import safe_resolve


class RootResponse(BaseModel):
    id: str
    label: str
    media_type: str
    path: str
    writable: bool
    exists: bool


class BrowseItem(BaseModel):
    name: str
    rel_path: str
    has_children: bool


class LibraryItem(BaseModel):
    folder: str
    title: str
    year: int | None
    provider_ids: dict[str, str]
    media_type: str


def create_roots_router(registry: RootRegistry) -> APIRouter:
    router = APIRouter(prefix="/api")

    def get_root(root_id: str) -> LibraryRoot:
        root = registry.get(root_id)
        if root is None:
            raise HTTPException(status_code=404, detail="Library root not found")
        return root

    @router.get("/roots", operation_id="listRoots", tags=["roots"])
    async def list_roots() -> list[RootResponse]:
        result: list[RootResponse] = []
        for root in registry.all():
            status = registry.status(root)
            result.append(
                RootResponse(
                    id=root.id,
                    label=root.label,
                    media_type=root.media_type,
                    path=str(root.path),
                    writable=bool(status["writable"]),
                    exists=bool(status["exists"]),
                )
            )
        return result

    @router.get("/roots/{root_id}/browse", operation_id="browseRoot", tags=["roots"])
    async def browse_root(
        root_id: str,
        path: str = Query(default="", max_length=4096),
    ) -> list[BrowseItem]:
        root = get_root(root_id)
        try:
            base = safe_resolve(Path(str(root.path)), path)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not base.is_dir():
            raise HTTPException(status_code=404, detail="Browse path not found")

        result: list[BrowseItem] = []
        for child in sorted(base.iterdir(), key=lambda item: item.name):
            if child.is_symlink():
                continue
            if not child.is_dir():
                continue
            rel = child.relative_to(root.path).as_posix()
            has_children = any(
                item.is_dir() and not item.is_symlink()
                for item in child.iterdir()
            )
            result.append(BrowseItem(name=child.name, rel_path=rel, has_children=has_children))
        return result

    @router.get("/roots/{root_id}/items", operation_id="listRootItems", tags=["roots"])
    async def list_items(root_id: str) -> list[LibraryItem]:
        root = get_root(root_id)
        if not root.path.is_dir():
            raise HTTPException(status_code=404, detail="Library root is missing")

        result: list[LibraryItem] = []
        for child in sorted(root.path.iterdir(), key=lambda item: item.name):
            if child.is_symlink() or not child.is_dir():
                continue
            match = re.fullmatch(r"(.+?) \((\d{4})\)(?: \[(.+)\])?", child.name)
            title = match.group(1) if match else child.name
            year = int(match.group(2)) if match and match.group(2) else None
            provider_ids: dict[str, str] = {}
            if match and match.group(3):
                for provider_tag in match.group(3).split("] ["):
                    provider_match = re.fullmatch(r"(tmdb|imdb|tvdb)id-(.+)", provider_tag)
                    if provider_match:
                        provider_ids[provider_match.group(1)] = provider_match.group(2)
            result.append(
                LibraryItem(
                    folder=child.name,
                    title=title,
                    year=year,
                    provider_ids=provider_ids,
                    media_type=root.media_type,
                )
            )
        return result

    return router
