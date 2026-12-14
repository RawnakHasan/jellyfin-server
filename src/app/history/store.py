import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, cast
from uuid import uuid4

from pydantic import BaseModel


class HistoryEntry(BaseModel):
    rel_path: str
    type: Literal["dir", "file"]


class HistoryRecord(BaseModel):
    id: str
    root_id: str
    created_at: str
    entries: list[HistoryEntry]
    undone: bool = False


class HistoryStore:
    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "history.sqlite3"
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS history (
                    id TEXT PRIMARY KEY,
                    root_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    undone INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS history_entries (
                    history_id TEXT NOT NULL,
                    rel_path TEXT NOT NULL,
                    type TEXT NOT NULL,
                    PRIMARY KEY(history_id, rel_path),
                    FOREIGN KEY(history_id) REFERENCES history(id)
                )
                """
            )

    def record(
        self,
        root_id: str,
        created: list[tuple[str, Literal["dir", "file"]]],
    ) -> HistoryRecord:
        history_id = str(uuid4())
        created_at = datetime.now(UTC).isoformat()
        entries = [
            HistoryEntry(rel_path=rel_path, type=entry_type)
            for rel_path, entry_type in created
        ]
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "INSERT INTO history(id, root_id, created_at, undone) VALUES (?, ?, ?, 0)",
                (history_id, root_id, created_at),
            )
            connection.executemany(
                """
                INSERT INTO history_entries(history_id, rel_path, type)
                VALUES (?, ?, ?)
                """,
                [(history_id, entry.rel_path, entry.type) for entry in entries],
            )
        return HistoryRecord(
            id=history_id,
            root_id=root_id,
            created_at=created_at,
            entries=entries,
            undone=False,
        )

    def get(self, history_id: str) -> HistoryRecord | None:
        with sqlite3.connect(self.path) as connection:
            row = connection.execute(
                "SELECT id, root_id, created_at, undone FROM history WHERE id = ?",
                (history_id,),
            ).fetchone()
            if row is None:
                return None
            entry_rows = connection.execute(
                """
                SELECT rel_path, type
                FROM history_entries
                WHERE history_id = ?
                """,
                (history_id,),
            ).fetchall()
        return HistoryRecord(
            id=str(row[0]),
            root_id=str(row[1]),
            created_at=str(row[2]),
            entries=[
                HistoryEntry(
                    rel_path=str(rel_path),
                    type=cast(Literal["dir", "file"], str(entry_type)),
                )
                for rel_path, entry_type in entry_rows
            ],
            undone=bool(row[3]),
        )

    def list(self) -> list[HistoryRecord]:
        with sqlite3.connect(self.path) as connection:
            rows = connection.execute(
                """
                SELECT id, root_id, created_at, undone
                FROM history
                ORDER BY created_at DESC
                """
            ).fetchall()
        records: list[HistoryRecord] = []
        for row in rows:
            record = self.get(str(row[0]))
            if record is not None:
                records.append(record)
        return records

    def mark_undone(self, history_id: str) -> None:
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "UPDATE history SET undone = 1 WHERE id = ?",
                (history_id,),
            )
