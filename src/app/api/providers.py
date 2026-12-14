from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.providers.errors import ProviderNotConfiguredError
from app.providers.models import EpisodeInfo, SearchResult, TitleDetails
from app.providers.registry import ProviderRegistry


class ProviderResponse(BaseModel):
    id: str
    label: str
    media_types: list[str]
    configured: bool


def create_provider_router(registry: ProviderRegistry) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/providers", operation_id="listProviders", tags=["providers"])
    async def list_providers() -> list[ProviderResponse]:
        return [
            ProviderResponse(
                id=provider.id,
                label=provider.label,
                media_types=list(provider.media_types),
                configured=provider.configured,
            )
            for provider in registry.all()
        ]

    @router.get("/search", operation_id="searchTitles", tags=["providers"])
    async def search(
        q: str = Query(min_length=1),
        media_type: Literal["movie", "show"] = "movie",
        provider: str | None = None,
        year: int | None = None,
        refresh: bool = False,
    ) -> list[SearchResult]:
        selected = (
            [registry.configured(provider)]
            if provider
            else [
                item
                for item in registry.all()
                if item.configured and media_type in item.media_types
            ]
        )
        if not selected or selected == [None]:
            if provider:
                raise ProviderNotConfiguredError(f"{provider} is not configured")
            raise HTTPException(
                status_code=400,
                detail="No provider is configured for this media type",
            )

        results: list[SearchResult] = []
        for item in selected:
            if item is None:
                raise ProviderNotConfiguredError(f"{provider} is not configured")
            if media_type not in item.media_types:
                continue
            results.extend(await item.search(q, media_type, year, refresh))
        return results

    @router.get(
        "/titles/{provider_id}/{title_id}",
        operation_id="getTitle",
        tags=["providers"],
    )
    async def get_title(
        provider_id: str,
        title_id: str,
        media_type: Literal["movie", "show"] = "movie",
        refresh: bool = False,
    ) -> TitleDetails:
        provider = registry.configured(provider_id)
        if provider is None:
            raise ProviderNotConfiguredError(f"{provider_id} is not configured")
        return await provider.get_title(title_id, media_type, refresh)

    @router.get(
        "/titles/{provider_id}/{title_id}/seasons/{season}/episodes",
        operation_id="getSeasonEpisodes",
        tags=["providers"],
    )
    async def get_season_episodes(
        provider_id: str,
        title_id: str,
        season: int,
        refresh: bool = False,
    ) -> list[EpisodeInfo]:
        del refresh
        provider = registry.configured(provider_id)
        if provider is None:
            raise ProviderNotConfiguredError(f"{provider_id} is not configured")
        return await provider.get_season_episodes(title_id, season)

    return router
