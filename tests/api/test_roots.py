import httpx
import pytest

from app.core.config import LibraryRoot
from app.main import app, root_registry


@pytest.mark.asyncio
async def test_list_roots(monkeypatch, tmp_path) -> None:
    tmp_path.mkdir(exist_ok=True)
    root = LibraryRoot(
        id="movies",
        label="Movies",
        path=tmp_path,
        media_type="movie",
    )
    monkeypatch.setattr(root_registry, "_roots", {"movies": root})

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/roots")

    assert response.status_code == 200
    assert response.json()[0]["id"] == "movies"


@pytest.mark.asyncio
async def test_browse_and_items(monkeypatch, tmp_path) -> None:
    root = LibraryRoot(
        id="movies",
        label="Movies",
        path=tmp_path,
        media_type="movie",
    )
    (tmp_path / "Blade Runner (1982)").mkdir()
    monkeypatch.setattr(root_registry, "_roots", {"movies": root})

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        browse = await client.get("/api/roots/movies/browse")
        items = await client.get("/api/roots/movies/items")

    assert browse.status_code == 200
    assert browse.json()[0]["name"] == "Blade Runner (1982)"
    assert items.status_code == 200
    assert items.json()[0]["title"] == "Blade Runner"
    assert items.json()[0]["year"] == 1982


@pytest.mark.asyncio
async def test_browse_rejects_traversal(monkeypatch, tmp_path) -> None:
    root = LibraryRoot(
        id="movies",
        label="Movies",
        path=tmp_path,
        media_type="movie",
    )
    monkeypatch.setattr(root_registry, "_roots", {"movies": root})

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/api/roots/movies/browse",
            params={"path": "../outside"},
        )

    assert response.status_code == 400
