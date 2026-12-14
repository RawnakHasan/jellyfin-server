import httpx
from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import Settings
from app.providers.errors import ProviderError
from app.providers.http import request_json


class JellyfinStatus(BaseModel):
    configured: bool
    url: str | None = None


class JellyfinRefreshResponse(BaseModel):
    accepted: bool


def create_jellyfin_router(settings: Settings) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get(
        "/jellyfin/status",
        operation_id="getJellyfinStatus",
        tags=["jellyfin"],
    )
    async def jellyfin_status() -> JellyfinStatus:
        configured = bool(settings.jellyfin_url and settings.jellyfin_api_key)
        return JellyfinStatus(configured=configured, url=settings.jellyfin_url)

    @router.post(
        "/jellyfin/refresh",
        operation_id="refreshJellyfin",
        tags=["jellyfin"],
    )
    async def jellyfin_refresh() -> JellyfinRefreshResponse:
        if not settings.jellyfin_url or not settings.jellyfin_api_key:
            raise ProviderError("Jellyfin is not configured")
        async with httpx.AsyncClient(
            base_url=settings.jellyfin_url,
            timeout=httpx.Timeout(10.0),
        ) as client:
            await request_json(
                client,
                "POST",
                "/Library/Refresh",
                headers={"X-Emby-Token": settings.jellyfin_api_key},
            )
        return JellyfinRefreshResponse(accepted=True)

    return router
