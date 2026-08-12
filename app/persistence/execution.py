"""SQLite tool execution journal and idempotent mock external system."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from app.domain.enums import ToolName
from app.tools.reliability import ExecutionRecord, ExecutionStatus


class SqliteExecutionJournal:
    def __init__(self, db_path: str | Path) -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tool_executions (
                idempotency_key TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                action_id TEXT NOT NULL,
                tool TEXT NOT NULL,
                canonical_args TEXT NOT NULL,
                attempt INTEGER NOT NULL,
                status TEXT NOT NULL,
                receipt_json TEXT,
                error_code TEXT,
                retryable INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        self._conn.commit()

    def get(self, idempotency_key: str) -> ExecutionRecord | None:
        row = self._conn.execute(
            "SELECT * FROM tool_executions WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        return self._record(row) if row else None

    def begin(
        self,
        *,
        idempotency_key: str,
        run_id: str,
        action_id: str,
        tool: ToolName,
        canonical_args: str,
    ) -> ExecutionRecord:
        with self._conn:
            row = self._conn.execute(
                "SELECT status, attempt, canonical_args FROM tool_executions WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if row is None:
                self._conn.execute(
                    """
                    INSERT INTO tool_executions (
                        idempotency_key, run_id, action_id, tool, canonical_args,
                        attempt, status, retryable
                    ) VALUES (?, ?, ?, ?, ?, 1, ?, 0)
                    """,
                    (
                        idempotency_key,
                        run_id,
                        action_id,
                        tool.value,
                        canonical_args,
                        ExecutionStatus.RUNNING.value,
                    ),
                )
            else:
                if row["canonical_args"] != canonical_args:
                    raise RuntimeError("idempotency key collision with different args")
                if row["status"] != ExecutionStatus.SUCCEEDED.value:
                    self._conn.execute(
                        """
                        UPDATE tool_executions
                        SET attempt = attempt + 1, status = ?, error_code = NULL,
                            retryable = 0
                        WHERE idempotency_key = ?
                        """,
                        (ExecutionStatus.RUNNING.value, idempotency_key),
                    )
        record = self.get(idempotency_key)
        assert record is not None
        return record

    def succeed(self, idempotency_key: str, receipt: dict) -> ExecutionRecord:
        with self._conn:
            self._conn.execute(
                """
                UPDATE tool_executions
                SET status = ?, receipt_json = ?, error_code = NULL, retryable = 0
                WHERE idempotency_key = ?
                """,
                (
                    ExecutionStatus.SUCCEEDED.value,
                    json.dumps(receipt, ensure_ascii=False, sort_keys=True),
                    idempotency_key,
                ),
            )
        record = self.get(idempotency_key)
        assert record is not None
        return record

    def fail(
        self,
        idempotency_key: str,
        *,
        error_code: str,
        retryable: bool,
    ) -> ExecutionRecord:
        with self._conn:
            self._conn.execute(
                """
                UPDATE tool_executions
                SET status = ?, error_code = ?, retryable = ?
                WHERE idempotency_key = ?
                """,
                (
                    ExecutionStatus.FAILED.value,
                    error_code,
                    int(retryable),
                    idempotency_key,
                ),
            )
        record = self.get(idempotency_key)
        assert record is not None
        return record

    def reset(self) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM tool_executions")

    @staticmethod
    def _record(row: sqlite3.Row) -> ExecutionRecord:
        return ExecutionRecord(
            idempotency_key=row["idempotency_key"],
            run_id=row["run_id"],
            action_id=row["action_id"],
            tool=ToolName(row["tool"]),
            canonical_args=row["canonical_args"],
            attempt=row["attempt"],
            status=ExecutionStatus(row["status"]),
            receipt=json.loads(row["receipt_json"]) if row["receipt_json"] else None,
            error_code=row["error_code"],
            retryable=bool(row["retryable"]),
        )


class SqliteMockToolStore:
    """A tiny fake external system with UNIQUE idempotency keys."""

    def __init__(self, db_path: str | Path) -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS mock_side_effects (
                idempotency_key TEXT PRIMARY KEY,
                tool TEXT NOT NULL,
                receipt_json TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def lookup(self, tool: ToolName, idempotency_key: str) -> dict | None:
        row = self._conn.execute(
            """
            SELECT receipt_json FROM mock_side_effects
            WHERE idempotency_key = ? AND tool = ?
            """,
            (idempotency_key, tool.value),
        ).fetchone()
        return json.loads(row["receipt_json"]) if row else None

    def put(self, tool: ToolName, idempotency_key: str, receipt: dict) -> dict:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO mock_side_effects (idempotency_key, tool, receipt_json)
                VALUES (?, ?, ?)
                ON CONFLICT(idempotency_key) DO NOTHING
                """,
                (
                    idempotency_key,
                    tool.value,
                    json.dumps(receipt, ensure_ascii=False, sort_keys=True),
                ),
            )
        stored = self.lookup(tool, idempotency_key)
        if stored is None:
            raise RuntimeError("mock external write was not persisted")
        return stored

    def count(self, tool: ToolName) -> int:
        return int(
            self._conn.execute(
                "SELECT COUNT(*) FROM mock_side_effects WHERE tool = ?",
                (tool.value,),
            ).fetchone()[0]
        )

    @property
    def drafts(self) -> list[dict]:
        return self._list(ToolName.MAIL_SAVE_DRAFT)

    @property
    def tasks(self) -> list[dict]:
        return self._list(ToolName.TASK_CREATE)

    @property
    def messages(self) -> list[dict]:
        return self._list(ToolName.MAIL_SEND)

    @property
    def calendar_events(self) -> list[dict]:
        return self._list(ToolName.CALENDAR_CREATE_EVENT)

    def _list(self, tool: ToolName) -> list[dict]:
        rows = self._conn.execute(
            "SELECT receipt_json FROM mock_side_effects WHERE tool = ? ORDER BY rowid",
            (tool.value,),
        ).fetchall()
        return [json.loads(row["receipt_json"]) for row in rows]

    def reset(self) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM mock_side_effects")
