from typing import Literal, Protocol

from app.providers.models import EpisodeInfo, SearchResult, TitleDetails


class Provider(Protocol):
    id: str
    label: str
    media_types: list[Literal["movie", "show"]]
    configured: bool

    async def search(
        self,
        query: str,
        media_type: Literal["movie", "show"],
        year: int | None = None,
        refresh: bool = False,
    ) -> list[SearchResult]: ...

    async def get_title(
        self,
        title_id: str,
        media_type: Literal["movie", "show"],
        refresh: bool = False,
    ) -> TitleDetails: ...

    async def get_season_episodes(
        self,
        title_id: str,
        season: int,
    ) -> list[EpisodeInfo]: ...
