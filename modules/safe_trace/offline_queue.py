from __future__ import annotations

import json
import sqlite3
from pathlib import Path


class OfflineQueue:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS sync_queue (
                    event_id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                    status TEXT NOT NULL, retry_count INTEGER NOT NULL DEFAULT 0,
                    last_attempt TEXT, next_retry TEXT, created_at TEXT NOT NULL,
                    synced_at TEXT, error_message TEXT)"""
            )

    def enqueue(self, event_id: str, payload: dict, created_at: str) -> None:
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "INSERT OR IGNORE INTO sync_queue(event_id,payload,status,created_at) VALUES(?,?,?,?)",
                (event_id, json.dumps(payload), "PENDING_SYNC", created_at),
            )

    def pending(self, limit: int = 100) -> list[tuple[str, dict]]:
        with sqlite3.connect(self.path) as connection:
            rows = connection.execute(
                "SELECT event_id,payload FROM sync_queue WHERE status IN ('PENDING_SYNC','FAILED') ORDER BY created_at LIMIT ?",
                (limit,),
            ).fetchall()
        return [(event_id, json.loads(payload)) for event_id, payload in rows]

    def mark_synced(self, event_id: str, synced_at: str) -> None:
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "UPDATE sync_queue SET status='SYNCED', synced_at=? WHERE event_id=?",
                (synced_at, event_id),
            )

    def mark_failed(self, event_id: str, error: str) -> None:
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "UPDATE sync_queue SET status='FAILED', retry_count=retry_count+1, error_message=? WHERE event_id=?",
                (error[:500], event_id),
            )

    def status_counts(self) -> dict[str, int]:
        with sqlite3.connect(self.path) as connection:
            rows = connection.execute("SELECT status, COUNT(*) FROM sync_queue GROUP BY status").fetchall()
        return {status: count for status, count in rows}
