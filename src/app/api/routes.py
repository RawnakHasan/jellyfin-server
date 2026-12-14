from fastapi import APIRouter

from app import __version__
from app.core.config import Settings


def create_router(settings: Settings) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get(
        "/health",
        operation_id="getHealth",
        tags=["health"],
        summary="Get server health",
    )
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    return router
