import httpx
import pytest

from app.core.config import LibraryRoot
from app.main import app, root_registry


@pytest.mark.asyncio
async def test_settings_round_trip(tmp_path) -> None:
    del tmp_path
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        initial = await client.get("/api/settings")
        changed = await client.patch(
            "/api/settings",
            json={"placeholder_style": "empty_mkv", "include_episode_titles": True},
        )

    assert initial.status_code == 200
    assert initial.json()["placeholder_style"] == "disc"
    assert changed.status_code == 200
    assert changed.json()["placeholder_style"] == "empty_mkv"
    assert changed.json()["include_episode_titles"] is True
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        await client.patch(
            "/api/settings",
            json={"placeholder_style": "disc", "include_episode_titles": False},
        )


@pytest.mark.asyncio
async def test_movie_plan_apply_round_trip(monkeypatch, tmp_path) -> None:
    root = LibraryRoot(
        id="movies",
        label="Movies",
        path=tmp_path,
        media_type="movie",
    )
    monkeypatch.setattr(root_registry, "_roots", {"movies": root})

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        created = await client.post(
            "/api/plans",
            json={
                "root_id": "movies",
                "media_type": "movie",
                "title": "Blade Runner",
                "year": 1982,
                "movie_versions": [],
            },
        )
        plan_id = created.json()["plan_id"]
        applied = await client.post(f"/api/plans/{plan_id}/apply")
        reapplied = await client.post(f"/api/plans/{plan_id}/apply")

    assert created.status_code == 200
    assert created.json()["summary"]["dirs_new"] == 1
    assert created.json()["summary"]["files_new"] == 1
    assert applied.status_code == 200
    assert applied.json()["created"]
    assert reapplied.status_code == 200
    assert reapplied.json()["created"] == []


@pytest.mark.asyncio
async def test_show_manual_and_provider_plan(monkeypatch, tmp_path) -> None:
    root = LibraryRoot(
        id="shows",
        label="Shows",
        path=tmp_path,
        media_type="show",
    )
    monkeypatch.setattr(root_registry, "_roots", {"shows": root})

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        manual = await client.post(
            "/api/plans",
            json={
                "root_id": "shows",
                "media_type": "show",
                "title": "Manual Show",
                "year": 2024,
                "seasons": [{"number": 1, "episode_count": 3}],
            },
        )
        provider = await client.post(
            "/api/plans",
            json={
                "root_id": "shows",
                "media_type": "show",
                "title": "Series",
                "year": 2020,
                "provider_ids": {"tvdb": 12345},
                "seasons": [{"number": 1, "episode_count": 2}],
            },
        )

    assert manual.status_code == 200
    assert provider.status_code == 200
    assert any(
        entry["rel_path"].endswith("Manual Show S01E01.disc")
        for entry in manual.json()["entries"]
    )
    assert provider.json()["entries"][0]["rel_path"].endswith("[tvdbid-12345]")


@pytest.mark.asyncio
async def test_expired_plan_and_conflict(monkeypatch, tmp_path) -> None:
    root = LibraryRoot(
        id="movies",
        label="Movies",
        path=tmp_path,
        media_type="movie",
    )
    monkeypatch.setattr(root_registry, "_roots", {"movies": root})
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        missing = await client.post("/api/plans/missing/apply")

        created = await client.post(
            "/api/plans",
            json={
                "root_id": "movies",
                "media_type": "movie",
                "title": "Conflict",
                "year": 2025,
            },
        )
        plan_id = created.json()["plan_id"]
        (tmp_path / "Conflict (2025)").write_text("file where directory needed")
        conflict = await client.post(f"/api/plans/{plan_id}/apply")

    assert missing.status_code == 410
    assert missing.json()["error"]["code"] == "PLAN_EXPIRED"
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "PLAN_CONFLICT"
