import httpx
import pytest

from app.main import app


@pytest.mark.asyncio
async def test_provider_missing_key_error() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/search",
            params={"q": "Matrix", "provider": "tmdb"},
        )

    assert response.status_code in {400, 502}
    if response.status_code == 400:
        assert response.json()["error"]["code"] == "PROVIDER_NOT_CONFIGURED"
