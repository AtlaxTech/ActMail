"""SQLite read model for runs and redacted trace events."""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from app.domain.enums import RunStatus
from app.domain.trace import RunProjection, RunSummary, TraceEvent


TERMINAL_STATUSES = {
    RunStatus.SUCCEEDED,
    RunStatus.PARTIAL,
    RunStatus.REJECTED,
    RunStatus.FAILED,
}


class RunRepository:
    def __init__(self, db_path: str | Path) -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY,
                thread_id TEXT NOT NULL UNIQUE,
                user_id TEXT NOT NULL,
                email_id TEXT NOT NULL,
                status TEXT NOT NULL,
                state_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_runs_email_status
            ON runs(email_id, status);

            CREATE TABLE IF NOT EXISTS trace_events (
                event_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                sequence INTEGER NOT NULL,
                node TEXT NOT NULL,
                event_type TEXT NOT NULL,
                status TEXT NOT NULL,
                started_at TEXT NOT NULL,
                ended_at TEXT NOT NULL,
                duration_ms REAL NOT NULL,
                details_json TEXT NOT NULL,
                UNIQUE(run_id, sequence),
                FOREIGN KEY(run_id) REFERENCES runs(run_id)
            );
            """
        )
        self._conn.commit()

    def create(
        self,
        *,
        run_id: str,
        thread_id: str,
        user_id: str,
        email_id: str,
        state: dict,
    ) -> RunProjection:
        now = datetime.now(UTC)
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO runs (
                    run_id, thread_id, user_id, email_id, status, state_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    thread_id,
                    user_id,
                    email_id,
                    RunStatus.CREATED.value,
                    json.dumps(state, ensure_ascii=False, sort_keys=True),
                    now.isoformat(),
                    now.isoformat(),
                ),
            )
        projection = self.get(run_id)
        assert projection is not None
        return projection

    def save_state(self, run_id: str, state: dict) -> RunProjection:
        status_value = state["status"]
        if hasattr(status_value, "value"):
            status_value = status_value.value
        with self._conn:
            changed = self._conn.execute(
                """
                UPDATE runs SET status = ?, state_json = ?, updated_at = ?
                WHERE run_id = ?
                """,
                (
                    status_value,
                    json.dumps(state, ensure_ascii=False, sort_keys=True),
                    datetime.now(UTC).isoformat(),
                    run_id,
                ),
            ).rowcount
        if changed != 1:
            raise KeyError(run_id)
        projection = self.get(run_id)
        assert projection is not None
        return projection

    def get(self, run_id: str) -> RunProjection | None:
        row = self._conn.execute(
            "SELECT * FROM runs WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        if row is None:
            return None
        return RunProjection(
            run_id=row["run_id"],
            thread_id=row["thread_id"],
            user_id=row["user_id"],
            email_id=row["email_id"],
            status=RunStatus(row["status"]),
            state=json.loads(row["state_json"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def active_for_email(self, email_id: str) -> RunProjection | None:
        terminal = tuple(status.value for status in TERMINAL_STATUSES)
        placeholders = ",".join("?" for _ in terminal)
        row = self._conn.execute(
            f"""
            SELECT run_id FROM runs
            WHERE email_id = ? AND status NOT IN ({placeholders})
            ORDER BY created_at DESC LIMIT 1
            """,
            (email_id, *terminal),
        ).fetchone()
        return self.get(row["run_id"]) if row else None

    def latest_for_email(self, email_id: str) -> RunProjection | None:
        """Return the newest run regardless of terminal status.

        Work Brief preparation uses this broader lookup to stay idempotent:
        a browser refresh must reuse a completed or paused run rather than
        starting the same email again and repeating safe side effects.
        """
        row = self._conn.execute(
            """
            SELECT run_id FROM runs
            WHERE email_id = ?
            ORDER BY created_at DESC LIMIT 1
            """,
            (email_id,),
        ).fetchone()
        return self.get(row["run_id"]) if row else None

    def append_event(self, event: TraceEvent) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO trace_events (
                    event_id, run_id, sequence, node, event_type, status,
                    started_at, ended_at, duration_ms, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.run_id,
                    event.sequence,
                    event.node,
                    event.event_type,
                    event.status,
                    event.started_at.isoformat(),
                    event.ended_at.isoformat(),
                    event.duration_ms,
                    json.dumps(event.details, ensure_ascii=False, sort_keys=True),
                ),
            )

    def events(self, run_id: str) -> list[TraceEvent]:
        rows = self._conn.execute(
            "SELECT * FROM trace_events WHERE run_id = ? ORDER BY sequence",
            (run_id,),
        ).fetchall()
        return [
            TraceEvent(
                event_id=row["event_id"],
                run_id=row["run_id"],
                sequence=row["sequence"],
                node=row["node"],
                event_type=row["event_type"],
                status=row["status"],
                started_at=row["started_at"],
                ended_at=row["ended_at"],
                duration_ms=row["duration_ms"],
                details=json.loads(row["details_json"]),
            )
            for row in rows
        ]

    def summary(self, run_id: str) -> RunSummary:
        projection = self.get(run_id)
        if projection is None:
            raise KeyError(run_id)
        events = self.events(run_id)
        usage = projection.state.get("usage", {})
        results = projection.state.get("action_results", [])
        retry_count = sum(max(int(result.get("attempt", 0)) - 1, 0) for result in results)
        return RunSummary(
            run_id=run_id,
            total_duration_ms=round(sum(event.duration_ms for event in events), 3),
            node_count=len(events),
            model_calls=int(usage.get("model_calls", 0)),
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
            retry_count=retry_count,
            estimated_cost_usd=float(usage.get("estimated_cost_usd", 0.0)),
        )

    def reset(self) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM trace_events")
            self._conn.execute("DELETE FROM runs")
