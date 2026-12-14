import httpx
import pytest
import respx
from fastapi import FastAPI

from app.api.auth import BearerAuthMiddleware
from app.api.jellyfin import create_jellyfin_router
from app.core.config import Settings


@pytest.mark.asyncio
async def test_bearer_auth_allows_health_and_rejects_api() -> None:
    test_app = FastAPI()
    test_app.add_middleware(BearerAuthMiddleware, api_token="secret")

    @test_app.get("/api/health")
    async def health():
        return {"status": "ok"}

    @test_app.get("/api/protected")
    async def protected():
        return {"ok": True}

    transport = httpx.ASGITransport(app=test_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        health_response = await client.get("/api/health")
        denied = await client.get("/api/protected")
        allowed = await client.get(
            "/api/protected",
            headers={"Authorization": "Bearer secret"},
        )

    assert health_response.status_code == 200
    assert denied.status_code == 401
    assert denied.json()["error"]["code"] == "UNAUTHORIZED"
    assert allowed.status_code == 200


@respx.mock
@pytest.mark.asyncio
async def test_jellyfin_status_and_refresh() -> None:
    settings = Settings(
        jellyfin_url="http://jellyfin:8096",
        jellyfin_api_key="secret",
    )
    test_app = FastAPI()
    test_app.include_router(create_jellyfin_router(settings))
    refresh = respx.post("http://jellyfin:8096/Library/Refresh").mock(
        return_value=httpx.Response(204)
    )

    transport = httpx.ASGITransport(app=test_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        status_response = await client.get("/api/jellyfin/status")
        refresh_response = await client.post("/api/jellyfin/refresh")

    assert status_response.status_code == 200
    assert status_response.json()["configured"] is True
    assert refresh_response.status_code == 200
    assert refresh_response.json() == {"accepted": True}
    assert refresh.called
