import hashlib
import sqlite3
import time
from pathlib import Path


class ProviderCache:
    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "provider-cache.sqlite3"
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS cache (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    expires_at REAL NOT NULL
                )
                """
            )

    def get(self, namespace: str, key: str) -> str | None:
        digest = hashlib.sha256(f"{namespace}:{key}".encode()).hexdigest()
        with sqlite3.connect(self.path) as connection:
            row = connection.execute(
                "SELECT value, expires_at FROM cache WHERE key = ?",
                (digest,),
            ).fetchone()
        if row is None or row[1] < time.time():
            return None
        return str(row[0])

    def set(self, namespace: str, key: str, value: str, ttl_seconds: int) -> None:
        digest = hashlib.sha256(f"{namespace}:{key}".encode()).hexdigest()
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                """
                INSERT INTO cache(key, value, expires_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    expires_at = excluded.expires_at
                """,
                (digest, value, time.time() + ttl_seconds),
            )
