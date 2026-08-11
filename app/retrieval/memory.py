"""Confirmed memory store (TECH_DESIGN §9.2).

Long-term, user-confirmed preferences. Persisted across runs. The
content_hash makes persist_confirmed_memory idempotent: replaying the
same confirmation does not create a duplicate.

Module 3 uses an in-process store; a later module can swap to SQLite
without changing the domain contract (MemoryCandidate).
"""
from __future__ import annotations

import hashlib
from datetime import UTC, datetime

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
