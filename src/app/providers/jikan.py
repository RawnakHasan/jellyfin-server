import asyncio
from datetime import date
from typing import Literal

import httpx

from app.providers.cache import ProviderCache
from app.providers.http import request_json
from app.providers.models import EpisodeInfo, SearchResult, SeasonInfo, TitleDetails


class JikanProvider:
    id = "jikan"
    label = "MyAnimeList (Jikan)"
    media_types: list[Literal["movie", "show"]] = ["movie", "show"]
    configured = True

    def __init__(self, cache: ProviderCache, client: httpx.AsyncClient | None = None) -> None:
        self.cache = cache
        self.client = client or httpx.AsyncClient(
            base_url="https://api.jikan.moe/v4",
            timeout=httpx.Timeout(15.0),
        )
        self._last_request = 0.0

    async def _throttled_json(self, url: str, params: dict[str, object] | None = None):
        now = asyncio.get_running_loop().time()
        delay = 1.0 - (now - self._last_request)
        if delay > 0:
            await asyncio.sleep(delay)
        self._last_request = asyncio.get_running_loop().time()
        return await request_json(self.client, "GET", url, params=params)

    async def search(
        self,
        query: str,
        media_type: Literal["movie", "show"],
        year: int | None = None,
        refresh: bool = False,
    ) -> list[SearchResult]:
        import json
        cache_key = f"{query}:{media_type}:{year or ''}"
        cached = self.cache.get("jikan-search", cache_key)
        if cached and not refresh:
            return [SearchResult.model_validate(item) for item in json.loads(cached)]
        mal_type = "movie" if media_type == "movie" else "tv"
        data = await self._throttled_json(
            "anime",
            {"q": query, "type": mal_type, "limit": 20},
        )
        results: list[SearchResult] = []
        for item in data.get("data", []):
            aired = item.get("aired", {}).get("prop", {}).get("from", {})
            item_year = aired.get("year")
            if year is not None and item_year != year:
                continue
            results.append(
                SearchResult(
                    provider="jikan",
                    id=str(item["mal_id"]),
                    media_type=media_type,
                    title=item.get("title") or "",
                    original_title=item.get("title_english"),
                    year=item_year,
                    poster_url=item.get("images", {}).get("jpg", {}).get("large_image_url"),
                    overview=item.get("synopsis"),
                )
            )
        self.cache.set(
            "jikan-search",
            cache_key,
            json.dumps([item.model_dump() for item in results]),
            3600,
        )
        return results

    async def get_title(
        self,
        title_id: str,
        media_type: Literal["movie", "show"],
        refresh: bool = False,
    ) -> TitleDetails:
        import json
        cached = self.cache.get("jikan-details", title_id)
        if cached and not refresh:
            return TitleDetails.model_validate_json(cached)
        data = await self._throttled_json(f"anime/{title_id}/full")
        item = data["data"]
        aired = item.get("aired", {}).get("prop", {}).get("from", {})
        year = aired.get("year")
        episode_count = item.get("episodes") or 0
        seasons = (
            [SeasonInfo(number=1, name="Season 01", episode_count=episode_count)]
            if media_type == "show" and episode_count
            else []
        )
        details = TitleDetails(
            provider="jikan",
            id=title_id,
            media_type=media_type,
            title=item.get("title") or "",
            original_title=item.get("title_english"),
            year=year,
            poster_url=item.get("images", {}).get("jpg", {}).get("large_image_url"),
            overview=item.get("synopsis"),
            provider_ids={"mal": str(title_id)},
            seasons=seasons,
        )
        self.cache.set(
            "jikan-details",
            title_id,
            json.dumps(details.model_dump()),
            86400,
        )
        return details

    async def get_season_episodes(
        self,
        title_id: str,
        season: int,
    ) -> list[EpisodeInfo]:
        del season
        data = await self._throttled_json(f"anime/{title_id}/episodes")
        today = date.today().isoformat()
        episodes: list[EpisodeInfo] = []
        for item in data.get("data", []):
            number = item.get("mal_id")
            if number is None:
                continue
            aired = item.get("aired")
            episodes.append(
                EpisodeInfo(
                    season=1,
                    number=number,
                    title=item.get("title"),
                    air_date=aired,
                    aired=bool(aired and aired[:10] <= today),
                )
            )
        return episodes
