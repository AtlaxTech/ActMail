"""Trace recorder that deliberately stores metadata, not email bodies."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.domain.trace import TraceEvent


class TraceRecorder:
    """Append ordered trace events to the queryable run projection.

    ``details`` is an allowlist constructed by the application service.  Raw
    email bodies, drafted bodies, and secrets are never accepted implicitly.
    """

    def __init__(self, repository) -> None:
        self._repository = repository

    def record(
        self,
        *,
        run_id: str,
        sequence: int,
        node: str,
        started_at: datetime,
        ended_at: datetime,
        status: str = "completed",
        event_type: str = "node.completed",
        details: dict | None = None,
    ) -> TraceEvent:
        event = TraceEvent(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            run_id=run_id,
            sequence=sequence,
            node=node,
            event_type=event_type,
            status=status,
            started_at=started_at.astimezone(UTC),
            ended_at=ended_at.astimezone(UTC),
            duration_ms=max((ended_at - started_at).total_seconds() * 1000, 0.0),
            details=details or {},
        )
        self._repository.append_event(event)
        return event
