import httpx
import pytest
import respx

from app.providers.cache import ProviderCache
from app.providers.jikan import JikanProvider
from app.providers.tvmaze import TVmazeProvider


@respx.mock
@pytest.mark.asyncio
async def test_tvmaze_search(tmp_path) -> None:
    respx.get("https://api.tvmaze.com/search/shows").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "show": {
                        "id": 82,
                        "name": "Example",
                        "premiered": "2010-01-01",
                        "summary": "<p>Overview</p>",
                        "image": None,
                    }
                }
            ],
        )
    )
    provider = TVmazeProvider(ProviderCache(tmp_path))

    results = await provider.search("Example", "show")

    assert results[0].id == "82"
    assert results[0].year == 2010


@respx.mock
@pytest.mark.asyncio
async def test_jikan_search(tmp_path) -> None:
    respx.get("https://api.jikan.moe/v4/anime").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "mal_id": 1,
                        "title": "Anime",
                        "title_english": "Anime",
                        "synopsis": "Overview",
                        "aired": {"prop": {"from": {"year": 2020}}},
                        "images": {"jpg": {"large_image_url": None}},
                    }
                ]
            },
        )
    )
    provider = JikanProvider(ProviderCache(tmp_path))

    results = await provider.search("Anime", "show")

    assert results[0].provider == "jikan"
    assert results[0].year == 2020
