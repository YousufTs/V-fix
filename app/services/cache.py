"""Small SQLite key-value cache with expiry, so repeated searches skip Gemini and YouTube."""

import hashlib
import json
import sqlite3
import time
from pathlib import Path


class Cache:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL, expires REAL NOT NULL)")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=5)

    def get(self, key: str):
        with self._connect() as db:
            row = db.execute("SELECT value, expires FROM cache WHERE key = ?", (key,)).fetchone()
            if row is None:
                return None
            if row[1] < time.time():
                db.execute("DELETE FROM cache WHERE key = ?", (key,))
                return None
        return json.loads(row[0])

    def set(self, key: str, value, ttl_seconds: float) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO cache (key, value, expires) VALUES (?, ?, ?)",
                (key, json.dumps(value, ensure_ascii=False), time.time() + ttl_seconds),
            )
            db.execute("DELETE FROM cache WHERE expires < ?", (time.time(),))


def make_key(*parts: str | bytes) -> str:
    digest = hashlib.sha256()
    for part in parts:
        digest.update(part if isinstance(part, bytes) else part.encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()
