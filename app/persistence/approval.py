"""SQLite projection of approval requests (TECH_DESIGN §9.1).

The graph checkpoint is the workflow's resumable truth.  This repository is
the queryable/auditable business projection used to prove that the exact
payload was pending and which decision was recorded.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from app.domain.approval import ApprovalDecision, ApprovalRequest
from app.domain.enums import ApprovalStatus


class ApprovalConflict(Exception):
    pass


class ApprovalRepository:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = str(db_path)
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS approval_requests (
                approval_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                decided_at TEXT,
                UNIQUE(run_id, payload_hash)
            )
            """
        )
        self._conn.commit()

    def save_pending(self, request: ApprovalRequest) -> ApprovalRequest:
        payload = request.model_dump(mode="json")
        self._conn.execute(
            """
            INSERT INTO approval_requests (
                approval_id, run_id, payload_hash, payload_json, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(approval_id) DO NOTHING
            """,
            (
                request.approval_id,
                request.run_id,
                request.payload_hash,
                json.dumps(payload, ensure_ascii=False, sort_keys=True),
                request.status.value,
                request.created_at.isoformat(),
            ),
        )
        self._conn.commit()
        stored = self.get(request.approval_id)
        if stored is None:
            raise RuntimeError("approval request was not persisted")
        if stored.payload_hash != request.payload_hash:
            raise ApprovalConflict("approval_id already belongs to a different payload")
        return stored

    def get(self, approval_id: str) -> ApprovalRequest | None:
        row = self._conn.execute(
            "SELECT payload_json, status FROM approval_requests WHERE approval_id = ?",
            (approval_id,),
        ).fetchone()
        if row is None:
            return None
        payload = json.loads(row["payload_json"])
        payload["status"] = row["status"]
        return ApprovalRequest.model_validate(payload)

    def record_decision(self, decision: ApprovalDecision) -> ApprovalRequest:
        target = (
            ApprovalStatus.APPROVED
            if decision.decision.value == "approve"
            else ApprovalStatus.REJECTED
        )
        with self._conn:
            row = self._conn.execute(
                "SELECT run_id, payload_hash, status FROM approval_requests WHERE approval_id = ?",
                (decision.approval_id,),
            ).fetchone()
            if row is None:
                raise ApprovalConflict("approval request does not exist")
            if row["run_id"] != decision.run_id or row["payload_hash"] != decision.payload_hash:
                raise ApprovalConflict("decision does not match the exact approval payload")
            current = ApprovalStatus(row["status"])
            if current == target:
                stored = self.get(decision.approval_id)
                assert stored is not None
                return stored
            if current != ApprovalStatus.PENDING:
                raise ApprovalConflict(f"approval is already {current.value}")
            self._conn.execute(
                "UPDATE approval_requests SET status = ?, decided_at = ? WHERE approval_id = ?",
                (target.value, decision.decided_at.isoformat(), decision.approval_id),
            )
        stored = self.get(decision.approval_id)
        assert stored is not None
        return stored

    def mark_consumed(self, approval_id: str) -> ApprovalRequest:
        with self._conn:
            changed = self._conn.execute(
                """
                UPDATE approval_requests SET status = ?, decided_at = COALESCE(decided_at, ?)
                WHERE approval_id = ? AND status = ?
                """,
                (
                    ApprovalStatus.CONSUMED.value,
                    datetime.now(UTC).isoformat(),
                    approval_id,
                    ApprovalStatus.APPROVED.value,
                ),
            ).rowcount
        if changed != 1:
            stored = self.get(approval_id)
            if stored is None or stored.status != ApprovalStatus.CONSUMED:
                raise ApprovalConflict("only an approved request can be consumed")
        stored = self.get(approval_id)
        assert stored is not None
        return stored

    def reset(self) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM approval_requests")
