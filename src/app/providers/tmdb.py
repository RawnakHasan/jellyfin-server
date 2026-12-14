from datetime import date
from typing import Literal

import httpx

from app.providers.cache import ProviderCache
from app.providers.errors import ProviderNotConfiguredError
from app.providers.http import request_json
from app.providers.models import EpisodeInfo, SearchResult, SeasonInfo, TitleDetails


class TMDBProvider:
    id = "tmdb"
    label = "The Movie Database"
    media_types: list[Literal["movie", "show"]] = ["movie", "show"]

    def __init__(
        self,
        api_key: str | None,
        read_token: str | None,
        cache: ProviderCache,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.read_token = read_token
        self.cache = cache
        self.client = client or httpx.AsyncClient(
            base_url="https://api.themoviedb.org/3",
            timeout=httpx.Timeout(10.0),
        )
        self.configured = bool(api_key or read_token)

    def _headers(self) -> dict[str, str]:
        if self.read_token:
            return {"Authorization": f"Bearer {self.read_token}"}
        return {}

    def _params(self, params: dict[str, object] | None = None) -> dict[str, object]:
        result = dict(params or {})
        if not self.read_token and self.api_key:
            result["api_key"] = self.api_key
        return result

    async def search(
        self,
        query: str,
        media_type: Literal["movie", "show"],
        year: int | None = None,
        refresh: bool = False,
    ) -> list[SearchResult]:
        if not self.configured:
            raise ProviderNotConfiguredError("TMDB is not configured")
        cache_key = f"{query}:{media_type}:{year or ''}"
        cached = self.cache.get("tmdb-search", cache_key)
        if cached and not refresh:
            import json
            return [SearchResult.model_validate(item) for item in json.loads(cached)]

        endpoint = "search/movie" if media_type == "movie" else "search/tv"
        params: dict[str, object] = {"query": query}
        if year:
            params["year" if media_type == "movie" else "first_air_date_year"] = year
        data = await request_json(
            self.client,
            "GET",
            endpoint,
            params=self._params(params),
            headers=self._headers(),
        )
        results: list[SearchResult] = []
        for item in data.get("results", [])[:20]:
            date_value = item.get("release_date") or item.get("first_air_date")
            year_value = int(date_value[:4]) if date_value else None
            results.append(
                SearchResult(
                    provider="tmdb",
                    id=str(item["id"]),
                    media_type=media_type,
                    title=item.get("title") or item.get("name") or "",
                    original_title=item.get("original_title") or item.get("original_name"),
                    year=year_value,
                    poster_url=(
                        f"https://image.tmdb.org/t/p/w500{item['poster_path']}"
                        if item.get("poster_path")
                        else None
                    ),
                    overview=item.get("overview"),
                )
            )
        import json
        self.cache.set(
            "tmdb-search",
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
        if not self.configured:
            raise ProviderNotConfiguredError("TMDB is not configured")
        cache_key = f"{title_id}:{media_type}"
        import json
        cached = self.cache.get("tmdb-details", cache_key)
        if cached and not refresh:
            return TitleDetails.model_validate_json(cached)

        endpoint = "movie" if media_type == "movie" else "tv"
        data = await request_json(
            self.client,
            "GET",
            f"{endpoint}/{title_id}",
            params=self._params({"append_to_response": "external_ids"}),
            headers=self._headers(),
        )
        external = data.get("external_ids") or {}
        provider_ids = {
            key: str(value)
            for key, value in {
                "tmdb": title_id,
                "imdb": external.get("imdb_id"),
                "tvdb": external.get("tvdb_id"),
            }.items()
            if value
        }
        date_value = data.get("release_date") or data.get("first_air_date")
        year_value = int(date_value[:4]) if date_value else None
        seasons: list[SeasonInfo] = []
        for season in data.get("seasons", []):
            air_date = season.get("air_date")
            seasons.append(
                SeasonInfo(
                    number=season["season_number"],
                    name=season.get("name") or f"Season {season['season_number']:02d}",
                    episode_count=season.get("episode_count") or 0,
                    air_year=int(air_date[:4]) if air_date else None,
                )
            )
        details = TitleDetails(
            provider="tmdb",
            id=title_id,
            media_type=media_type,
            title=data.get("title") or data.get("name") or "",
            original_title=data.get("original_title") or data.get("original_name"),
            year=year_value,
            poster_url=(
                f"https://image.tmdb.org/t/p/w500{data['poster_path']}"
                if data.get("poster_path")
                else None
            ),
            overview=data.get("overview"),
            provider_ids=provider_ids,
            seasons=seasons,
            specials_count=next(
                (season.episode_count for season in seasons if season.number == 0),
                0,
            ),
        )
        self.cache.set(
            "tmdb-details",
            cache_key,
            json.dumps(details.model_dump()),
            86400,
        )
        return details

    async def get_season_episodes(
        self,
        title_id: str,
        season: int,
    ) -> list[EpisodeInfo]:
        if not self.configured:
            raise ProviderNotConfiguredError("TMDB is not configured")
        data = await request_json(
            self.client,
            "GET",
            f"tv/{title_id}/season/{season}",
            params=self._params(),
            headers=self._headers(),
        )
        today = date.today().isoformat()
        return [
            EpisodeInfo(
                season=season,
                number=episode["episode_number"],
                title=episode.get("name"),
                air_date=episode.get("air_date"),
                aired=bool(episode.get("air_date") and episode["air_date"] <= today),
            )
            for episode in data.get("episodes", [])
        ]
