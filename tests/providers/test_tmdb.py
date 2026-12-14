import httpx
import pytest
import respx

from app.providers.cache import ProviderCache
from app.providers.tmdb import TMDBProvider


@respx.mock
@pytest.mark.asyncio
async def test_tmdb_search_and_details(tmp_path) -> None:
    route = respx.get("https://api.themoviedb.org/3/search/movie").mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "id": 603,
                        "title": "The Matrix",
                        "original_title": "The Matrix",
                        "release_date": "1999-03-31",
                        "poster_path": "/matrix.jpg",
                        "overview": "A hacker.",
                    }
                ]
            },
        )
    )
    provider = TMDBProvider(
        api_key="test-key",
        read_token=None,
        cache=ProviderCache(tmp_path),
    )

    results = await provider.search("The Matrix", "movie")

    assert route.called
    assert results[0].id == "603"
    assert results[0].year == 1999


@respx.mock
@pytest.mark.asyncio
async def test_tmdb_cache_hit(tmp_path) -> None:
    route = respx.get("https://api.themoviedb.org/3/search/movie").mock(
        return_value=httpx.Response(
            200,
            json={"results": [{"id": 603, "title": "The Matrix", "release_date": "1999-03-31"}]},
        )
    )
    provider = TMDBProvider("test-key", None, ProviderCache(tmp_path))

    await provider.search("Matrix", "movie")
    await provider.search("Matrix", "movie")

    assert route.call_count == 1


@respx.mock
@pytest.mark.asyncio
async def test_tmdb_retry_after_429(tmp_path) -> None:
    respx.get("https://api.themoviedb.org/3/search/movie").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "0"}),
            httpx.Response(200, json={"results": []}),
        ]
    )
    provider = TMDBProvider("test-key", None, ProviderCache(tmp_path))

    results = await provider.search("Retry", "movie")

    assert results == []
