from typing import Literal

import httpx

from app.providers.cache import ProviderCache
from app.providers.http import request_json
from app.providers.models import EpisodeInfo, SearchResult, SeasonInfo, TitleDetails


class TVmazeProvider:
    id = "tvmaze"
    label = "TVmaze"
    media_types: list[Literal["movie", "show"]] = ["show"]
    configured = True

    def __init__(self, cache: ProviderCache, client: httpx.AsyncClient | None = None) -> None:
        self.cache = cache
        self.client = client or httpx.AsyncClient(
            base_url="https://api.tvmaze.com",
            timeout=httpx.Timeout(10.0),
        )

    async def search(
        self,
        query: str,
        media_type: Literal["movie", "show"],
        year: int | None = None,
        refresh: bool = False,
    ) -> list[SearchResult]:
        if media_type != "show":
            return []
        import json
        cache_key = f"{query}:{year or ''}"
        cached = self.cache.get("tvmaze-search", cache_key)
        if cached and not refresh:
            return [SearchResult.model_validate(item) for item in json.loads(cached)]
        data = await request_json(self.client, "GET", "search/shows", params={"q": query})
        results: list[SearchResult] = []
        for item in data:
            show = item["show"]
            premiere = show.get("premiered")
            show_year = int(premiere[:4]) if premiere else None
            if year is not None and show_year != year:
                continue
            results.append(
                SearchResult(
                    provider="tvmaze",
                    id=str(show["id"]),
                    media_type="show",
                    title=show.get("name") or "",
                    original_title=None,
                    year=show_year,
                    poster_url=(
                        show["image"]["original"] if show.get("image") else None
                    ),
                    overview=(show.get("summary") or "").replace("<p>", "").replace("</p>", ""),
                )
            )
        self.cache.set(
            "tvmaze-search",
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
        cached = self.cache.get("tvmaze-details", title_id)
        if cached and not refresh:
            return TitleDetails.model_validate_json(cached)
        show = await request_json(
            self.client,
            "GET",
            f"shows/{title_id}",
            params={"embed": "episodes"},
        )
        episodes = show.get("_embedded", {}).get("episodes", [])
        counts: dict[int, int] = {}
        specials = 0
        for episode in episodes:
            season = episode.get("season")
            if season is None:
                continue
            if season == 0:
                specials += 1
            else:
                counts[season] = max(counts.get(season, 0), episode.get("number") or 0)
        seasons = [
            SeasonInfo(number=number, name=f"Season {number:02d}", episode_count=count)
            for number, count in sorted(counts.items())
        ]
        if specials:
            seasons.insert(
                0,
                SeasonInfo(number=0, name="Specials", episode_count=specials),
            )
        premiere = show.get("premiered")
        details = TitleDetails(
            provider="tvmaze",
            id=title_id,
            media_type="show",
            title=show.get("name") or "",
            year=int(premiere[:4]) if premiere else None,
            poster_url=show["image"]["original"] if show.get("image") else None,
            overview=(show.get("summary") or "").replace("<p>", "").replace("</p>", ""),
            provider_ids={"tvmaze": title_id},
            seasons=seasons,
            specials_count=specials,
        )
        self.cache.set(
            "tvmaze-details",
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
        data = await request_json(self.client, "GET", f"shows/{title_id}/episodes")
        return [
            EpisodeInfo(
                season=episode["season"],
                number=episode["number"],
                title=episode.get("name"),
                air_date=episode.get("airdate"),
                aired=bool(episode.get("airstamp")),
            )
            for episode in data
            if episode.get("season") == season
        ]
