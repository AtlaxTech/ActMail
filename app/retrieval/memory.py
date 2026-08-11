"""Confirmed memory store (TECH_DESIGN §9.2).

Long-term, user-confirmed preferences. Persisted across runs. The
content_hash makes persist_confirmed_memory idempotent: replaying the
same confirmation does not create a duplicate.

Module 3 uses an in-process store; a later module can swap to SQLite
without changing the domain contract (MemoryCandidate).
"""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from app.domain.context import MemoryCandidate


def _content_hash(content: str, user_id: str) -> str:
    return hashlib.sha256(f"{user_id}::{content}".encode()).hexdigest()


class MemoryStore:
    """In-process confirmed memory store (idempotent on content_hash)."""

    def __init__(self) -> None:
        self._by_hash: dict[str, MemoryCandidate] = {}

    def persist(self, user_id: str, content: str) -> MemoryCandidate:
        """Idempotent: same (user, content) returns the existing memory."""
        ch = _content_hash(content, user_id)
        if ch in self._by_hash:
            return self._by_hash[ch]
        mem = MemoryCandidate(
            memory_id=f"mem_{ch[:12]}",
            user_id=user_id,
            content=content,
            content_hash=ch,
            confirmed_at=datetime.now(UTC).isoformat(),
        )
        self._by_hash[ch] = mem
        return mem

    def list_for_user(self, user_id: str) -> list[MemoryCandidate]:
        return [m for m in self._by_hash.values() if m.user_id == user_id]

    def reset(self) -> None:
        self._by_hash.clear()


class SqliteMemoryStore:
    """Durable store for preferences the user explicitly confirmed.

    This adapter has the same tiny interface as ``MemoryStore``.  The
    workflow therefore depends on behavior (persist/list), not on SQLite.
    ``UNIQUE(user_id, content_hash)`` is the final idempotency guard when an
    HTTP request is replayed after a client timeout.
    """

    def __init__(self, db_path: str | Path) -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_memories (
                memory_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                content TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                confirmed_at TEXT NOT NULL,
                UNIQUE(user_id, content_hash)
            )
            """
        )
        self._conn.commit()

    def persist(self, user_id: str, content: str) -> MemoryCandidate:
        normalized = " ".join(content.strip().split())
        if not normalized:
            raise ValueError("confirmed memory cannot be empty")
        content_hash = _content_hash(normalized, user_id)
        candidate = MemoryCandidate(
            memory_id=f"mem_{content_hash[:12]}",
            user_id=user_id,
            content=normalized,
            content_hash=content_hash,
            confirmed_at=datetime.now(UTC).isoformat(),
        )
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO user_memories (
                    memory_id, user_id, content, content_hash, confirmed_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, content_hash) DO NOTHING
                """,
                (
                    candidate.memory_id,
                    candidate.user_id,
                    candidate.content,
                    candidate.content_hash,
                    candidate.confirmed_at,
                ),
            )
        row = self._conn.execute(
            """
            SELECT * FROM user_memories
            WHERE user_id = ? AND content_hash = ?
            """,
            (user_id, content_hash),
        ).fetchone()
        assert row is not None
        return self._candidate(row)

    def list_for_user(self, user_id: str) -> list[MemoryCandidate]:
        rows = self._conn.execute(
            """
            SELECT * FROM user_memories
            WHERE user_id = ? ORDER BY confirmed_at, memory_id
            """,
            (user_id,),
        ).fetchall()
        return [self._candidate(row) for row in rows]

    def reset(self) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM user_memories")

    @staticmethod
    def _candidate(row: sqlite3.Row) -> MemoryCandidate:
        return MemoryCandidate(
            memory_id=row["memory_id"],
            user_id=row["user_id"],
            content=row["content"],
            content_hash=row["content_hash"],
            confirmed_at=row["confirmed_at"],
        )
