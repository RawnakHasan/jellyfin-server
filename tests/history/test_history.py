import httpx
import pytest

from app.core.config import LibraryRoot
from app.history.store import HistoryStore
from app.main import app, root_registry


def test_history_record_and_lookup(tmp_path) -> None:
    store = HistoryStore(tmp_path)
    record = store.record(
        "movies",
        [("Movie (2021)", "dir"), ("Movie (2021)/Movie (2021).disc", "file")],
    )

    loaded = store.get(record.id)

    assert loaded is not None
    assert len(loaded.entries) == 2
    assert store.list()[0].id == record.id


@pytest.mark.asyncio
async def test_apply_then_undo(monkeypatch, tmp_path) -> None:
    root = LibraryRoot(
        id="movies",
        label="Movies",
        path=tmp_path,
        media_type="movie",
    )
    monkeypatch.setattr(root_registry, "_roots", {"movies": root})

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        plan_response = await client.post(
            "/api/plans",
            json={
                "root_id": "movies",
                "media_type": "movie",
                "title": "Undo Movie",
                "year": 2024,
            },
        )
        plan_id = plan_response.json()["plan_id"]
        apply_response = await client.post(f"/api/plans/{plan_id}/apply")
        history_id = apply_response.json()["history_id"]

        undo_response = await client.post(f"/api/history/{history_id}/undo")
        double_undo = await client.post(f"/api/history/{history_id}/undo")

    assert apply_response.status_code == 200
    assert undo_response.status_code == 200
    assert undo_response.json()["removed"]
    assert not (tmp_path / "Undo Movie (2024)").exists()
    assert double_undo.status_code == 200
    assert double_undo.json()["removed"] == []


@pytest.mark.asyncio
async def test_undo_skips_modified_file(monkeypatch, tmp_path) -> None:
    root = LibraryRoot(
        id="movies",
        label="Movies",
        path=tmp_path,
        media_type="movie",
    )
    monkeypatch.setattr(root_registry, "_roots", {"movies": root})

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        plan_response = await client.post(
            "/api/plans",
            json={
                "root_id": "movies",
                "media_type": "movie",
                "title": "Modified",
                "year": 2023,
            },
        )
        plan_id = plan_response.json()["plan_id"]
        apply_response = await client.post(f"/api/plans/{plan_id}/apply")
        history_id = apply_response.json()["history_id"]

        placeholder = tmp_path / "Modified (2023)" / "Modified (2023).disc"
        placeholder.write_text("user added content")
        undo_response = await client.post(f"/api/history/{history_id}/undo")

    assert undo_response.status_code == 200
    skipped_paths = [
        item["rel_path"]
        for item in undo_response.json()["skipped"]
    ]
    assert "Modified (2023)/Modified (2023).disc" in skipped_paths
    assert placeholder.exists()
