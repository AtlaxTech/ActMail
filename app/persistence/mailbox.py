"""SQLite persistence for the demo mailbox product state.

The fixture emails remain immutable source records.  This repository stores
the user's mailbox decisions and AI product state separately, which keeps a
demo reset deterministic without pretending that UI state is part of the
email source.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _loads(value: str | None, default: Any) -> Any:
    return json.loads(value) if value else default


class MailboxRepository:
    def __init__(self, db_path: str | Path) -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._create_schema()

    def _create_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS mailbox_message_state (
                message_id TEXT PRIMARY KEY,
                unread INTEGER NOT NULL DEFAULT 1,
                starred INTEGER NOT NULL DEFAULT 0,
                archived INTEGER NOT NULL DEFAULT 0,
                snoozed_until TEXT,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS smart_labels (
                label_id TEXT PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                prompt TEXT NOT NULL,
                color TEXT NOT NULL,
                is_default INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS message_labels (
                message_id TEXT NOT NULL,
                label_id TEXT NOT NULL,
                source TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (message_id, label_id)
            );

            CREATE TABLE IF NOT EXISTS smart_filters (
                filter_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                prompt TEXT NOT NULL,
                action TEXT NOT NULL,
                action_value TEXT,
                enabled INTEGER NOT NULL DEFAULT 1,
                match_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mailbox_tasks (
                task_id TEXT PRIMARY KEY,
                message_id TEXT NOT NULL,
                title TEXT NOT NULL,
                due_at TEXT,
                status TEXT NOT NULL,
                source TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'none',
                notes TEXT NOT NULL DEFAULT '',
                flagged INTEGER NOT NULL DEFAULT 0,
                list_name TEXT NOT NULL DEFAULT 'Inbox',
                user_override INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mailbox_drafts (
                draft_id TEXT PRIMARY KEY,
                message_id TEXT,
                mode TEXT NOT NULL,
                to_json TEXT NOT NULL,
                cc_json TEXT NOT NULL,
                bcc_json TEXT NOT NULL,
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                attachments_json TEXT NOT NULL,
                style TEXT NOT NULL,
                language TEXT NOT NULL,
                status TEXT NOT NULL,
                payload_hash TEXT,
                scheduled_for TEXT,
                receipt_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS assistant_plans (
                plan_id TEXT PRIMARY KEY,
                command TEXT NOT NULL,
                actions_json TEXT NOT NULL,
                plan_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mailbox_ai_cache (
                message_id TEXT PRIMARY KEY,
                content_hash TEXT NOT NULL,
                model TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS provider_settings (
                settings_id INTEGER PRIMARY KEY CHECK (settings_id = 1),
                provider TEXT NOT NULL,
                base_url TEXT NOT NULL,
                model TEXT NOT NULL,
                api_key TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mailbox_accounts (
                account_id TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                display_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                is_default INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            """
        )
        task_columns = {
            row["name"]
            for row in self._conn.execute("PRAGMA table_info(mailbox_tasks)").fetchall()
        }
        task_migrations = {
            "priority": "TEXT NOT NULL DEFAULT 'none'",
            "notes": "TEXT NOT NULL DEFAULT ''",
            "flagged": "INTEGER NOT NULL DEFAULT 0",
            "list_name": "TEXT NOT NULL DEFAULT 'Inbox'",
        }
        for column, definition in task_migrations.items():
            if column not in task_columns:
                self._conn.execute(
                    f'ALTER TABLE mailbox_tasks ADD COLUMN "{column}" {definition}'
                )
        self._conn.commit()

    def ensure_account(
        self,
        *,
        account_id: str,
        provider: str,
        display_name: str,
        email: str,
    ) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO mailbox_accounts (
                    account_id, provider, display_name, email, is_default, created_at
                ) VALUES (?, ?, ?, ?, 1, ?)
                ON CONFLICT(account_id) DO UPDATE SET
                    provider = excluded.provider,
                    display_name = excluded.display_name,
                    email = excluded.email,
                    is_default = 1
                """,
                (account_id, provider, display_name, email, _now()),
            )

    def list_accounts(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM mailbox_accounts ORDER BY is_default DESC, rowid"
        ).fetchall()
        return [
            {
                "account_id": row["account_id"],
                "provider": row["provider"],
                "display_name": row["display_name"],
                "email": row["email"],
                "is_default": bool(row["is_default"]),
            }
            for row in rows
        ]

    def create_account(self, item: dict[str, Any]) -> dict[str, Any]:
        try:
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO mailbox_accounts (
                        account_id, provider, display_name, email, is_default, created_at
                    ) VALUES (?, ?, ?, ?, 0, ?)
                    """,
                    (
                        item["account_id"], item["provider"], item["display_name"],
                        item["email"], _now(),
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError("that mock email account is already connected") from exc
        return next(
            account
            for account in self.list_accounts()
            if account["account_id"] == item["account_id"]
        )

    def ensure_messages(self, message_ids: list[str]) -> list[str]:
        existing = set(self.message_states())
        added = [message_id for message_id in message_ids if message_id not in existing]
        if not added:
            return []
        timestamp = _now()
        with self._conn:
            self._conn.executemany(
                """
                INSERT INTO mailbox_message_state (message_id, updated_at)
                VALUES (?, ?)
                ON CONFLICT(message_id) DO NOTHING
                """,
                [(message_id, timestamp) for message_id in added],
            )
        return added

    def message_states(self) -> dict[str, dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM mailbox_message_state"
        ).fetchall()
        return {
            row["message_id"]: {
                "unread": bool(row["unread"]),
                "starred": bool(row["starred"]),
                "archived": bool(row["archived"]),
                "snoozed_until": row["snoozed_until"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        }

    def update_message(self, message_id: str, **changes: Any) -> dict[str, Any]:
        allowed = {"unread", "starred", "archived", "snoozed_until"}
        values = {key: value for key, value in changes.items() if key in allowed}
        if not values:
            return self.message_states()[message_id]
        columns = ", ".join(f"{key} = ?" for key in values)
        encoded = [int(value) if isinstance(value, bool) else value for value in values.values()]
        with self._conn:
            cursor = self._conn.execute(
                f"UPDATE mailbox_message_state SET {columns}, updated_at = ? WHERE message_id = ?",
                (*encoded, _now(), message_id),
            )
        if cursor.rowcount != 1:
            raise KeyError(message_id)
        return self.message_states()[message_id]

    def ensure_default_label(
        self, *, label_id: str, name: str, prompt: str, color: str
    ) -> None:
        timestamp = _now()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO smart_labels (
                    label_id, name, prompt, color, is_default, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT(label_id) DO UPDATE SET
                    name = excluded.name,
                    color = excluded.color,
                    is_default = 1
                """,
                (label_id, name, prompt, color, timestamp, timestamp),
            )

    def list_labels(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM smart_labels ORDER BY is_default DESC, created_at"
        ).fetchall()
        return [
            {
                "label_id": row["label_id"],
                "name": row["name"],
                "prompt": row["prompt"],
                "color": row["color"],
                "is_default": bool(row["is_default"]),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def label(self, label_id: str) -> dict[str, Any] | None:
        return next(
            (item for item in self.list_labels() if item["label_id"] == label_id),
            None,
        )

    def create_label(self, label: dict[str, Any]) -> dict[str, Any]:
        timestamp = _now()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO smart_labels (
                    label_id, name, prompt, color, is_default, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    label["label_id"],
                    label["name"],
                    label["prompt"],
                    label["color"],
                    timestamp,
                    timestamp,
                ),
            )
        stored = self.label(label["label_id"])
        assert stored is not None
        return stored

    def update_label(self, label_id: str, **changes: Any) -> dict[str, Any]:
        allowed = {"name", "prompt", "color"}
        values = {key: value for key, value in changes.items() if key in allowed and value is not None}
        if not values:
            stored = self.label(label_id)
            if stored is None:
                raise KeyError(label_id)
            return stored
        columns = ", ".join(f"{key} = ?" for key in values)
        with self._conn:
            cursor = self._conn.execute(
                f"UPDATE smart_labels SET {columns}, updated_at = ? WHERE label_id = ?",
                (*values.values(), _now(), label_id),
            )
        if cursor.rowcount != 1:
            raise KeyError(label_id)
        stored = self.label(label_id)
        assert stored is not None
        return stored

    def delete_label(self, label_id: str) -> None:
        with self._conn:
            self._conn.execute(
                "DELETE FROM message_labels WHERE label_id = ?", (label_id,)
            )
            cursor = self._conn.execute(
                "DELETE FROM smart_labels WHERE label_id = ? AND is_default = 0",
                (label_id,),
            )
        if cursor.rowcount != 1:
            raise KeyError(label_id)

    def set_message_label(
        self, *, message_id: str, label_id: str, source: str, applied: bool
    ) -> None:
        with self._conn:
            if applied:
                self._conn.execute(
                    """
                    INSERT INTO message_labels (message_id, label_id, source, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(message_id, label_id) DO UPDATE SET
                        source = excluded.source, updated_at = excluded.updated_at
                    """,
                    (message_id, label_id, source, _now()),
                )
            else:
                self._conn.execute(
                    "DELETE FROM message_labels WHERE message_id = ? AND label_id = ?",
                    (message_id, label_id),
                )

    def message_labels(self) -> dict[str, list[dict[str, str]]]:
        rows = self._conn.execute(
            "SELECT message_id, label_id, source FROM message_labels ORDER BY rowid"
        ).fetchall()
        result: dict[str, list[dict[str, str]]] = {}
        for row in rows:
            result.setdefault(row["message_id"], []).append(
                {"label_id": row["label_id"], "source": row["source"]}
            )
        return result

    def list_filters(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM smart_filters ORDER BY created_at"
        ).fetchall()
        return [
            {
                "filter_id": row["filter_id"],
                "name": row["name"],
                "prompt": row["prompt"],
                "action": row["action"],
                "action_value": row["action_value"],
                "enabled": bool(row["enabled"]),
                "match_count": row["match_count"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def create_filter(self, item: dict[str, Any]) -> dict[str, Any]:
        timestamp = _now()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO smart_filters (
                    filter_id, name, prompt, action, action_value, enabled,
                    match_count, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    item["filter_id"], item["name"], item["prompt"],
                    item["action"], item.get("action_value"), int(item["enabled"]),
                    timestamp, timestamp,
                ),
            )
        return self.filter(item["filter_id"])

    def filter(self, filter_id: str) -> dict[str, Any]:
        item = next(
            (value for value in self.list_filters() if value["filter_id"] == filter_id),
            None,
        )
        if item is None:
            raise KeyError(filter_id)
        return item

    def update_filter(self, filter_id: str, **changes: Any) -> dict[str, Any]:
        allowed = {"name", "prompt", "action", "action_value", "enabled", "match_count"}
        values = {key: value for key, value in changes.items() if key in allowed and value is not None}
        if values:
            columns = ", ".join(f"{key} = ?" for key in values)
            encoded = [int(value) if isinstance(value, bool) else value for value in values.values()]
            with self._conn:
                cursor = self._conn.execute(
                    f"UPDATE smart_filters SET {columns}, updated_at = ? WHERE filter_id = ?",
                    (*encoded, _now(), filter_id),
                )
            if cursor.rowcount != 1:
                raise KeyError(filter_id)
        return self.filter(filter_id)

    def delete_filter(self, filter_id: str) -> None:
        with self._conn:
            cursor = self._conn.execute(
                "DELETE FROM smart_filters WHERE filter_id = ?", (filter_id,)
            )
        if cursor.rowcount != 1:
            raise KeyError(filter_id)

    def ensure_task(self, task: dict[str, Any]) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO mailbox_tasks (
                    task_id, message_id, title, due_at, status, source,
                    priority, notes, flagged, list_name, user_override, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                ON CONFLICT(task_id) DO NOTHING
                """,
                (
                    task["task_id"], task["message_id"], task["title"],
                    task.get("due_at"), task["status"], task["source"],
                    task.get("priority", "none"), task.get("notes", ""),
                    int(task.get("flagged", False)), task.get("list_name", "Inbox"),
                    _now(),
                ),
            )

    def create_task(self, task: dict[str, Any]) -> dict[str, Any]:
        self.ensure_task(task)
        return next(
            item for item in self.list_tasks() if item["task_id"] == task["task_id"]
        )

    def list_tasks(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM mailbox_tasks ORDER BY due_at IS NULL, due_at, rowid"
        ).fetchall()
        return [
            {
                "task_id": row["task_id"],
                "message_id": row["message_id"],
                "title": row["title"],
                "due_at": row["due_at"],
                "status": row["status"],
                "source": row["source"],
                "priority": row["priority"],
                "notes": row["notes"],
                "flagged": bool(row["flagged"]),
                "list_name": row["list_name"],
                "user_override": bool(row["user_override"]),
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def update_task(self, task_id: str, *, user_override: bool, **changes: Any) -> dict[str, Any]:
        allowed = {
            "title", "due_at", "status", "priority", "notes", "flagged", "list_name"
        }
        values = {key: value for key, value in changes.items() if key in allowed}
        if not values:
            raise ValueError("at least one task field must be supplied")
        columns = ", ".join(f"{key} = ?" for key in values)
        encoded = [int(value) if isinstance(value, bool) else value for value in values.values()]
        with self._conn:
            cursor = self._conn.execute(
                f"""
                UPDATE mailbox_tasks
                SET {columns}, user_override = ?, updated_at = ?
                WHERE task_id = ?
                """,
                (*encoded, int(user_override), _now(), task_id),
            )
        if cursor.rowcount != 1:
            raise KeyError(task_id)
        return next(item for item in self.list_tasks() if item["task_id"] == task_id)

    def delete_task(self, task_id: str) -> None:
        with self._conn:
            cursor = self._conn.execute(
                "DELETE FROM mailbox_tasks WHERE task_id = ?", (task_id,)
            )
        if cursor.rowcount != 1:
            raise KeyError(task_id)

    def create_draft(self, draft: dict[str, Any]) -> dict[str, Any]:
        timestamp = _now()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO mailbox_drafts (
                    draft_id, message_id, mode, to_json, cc_json, bcc_json,
                    subject, body, attachments_json, style, language, status,
                    payload_hash, scheduled_for, receipt_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    draft["draft_id"], draft.get("message_id"), draft["mode"],
                    json.dumps(draft["to"]), json.dumps(draft["cc"]),
                    json.dumps(draft["bcc"]), draft["subject"], draft["body"],
                    json.dumps(draft.get("attachments", [])), draft["style"],
                    draft["language"], draft["status"], draft.get("payload_hash"),
                    draft.get("scheduled_for"), None, timestamp, timestamp,
                ),
            )
        return self.draft(draft["draft_id"])

    def draft(self, draft_id: str) -> dict[str, Any]:
        row = self._conn.execute(
            "SELECT * FROM mailbox_drafts WHERE draft_id = ?", (draft_id,)
        ).fetchone()
        if row is None:
            raise KeyError(draft_id)
        return {
            "draft_id": row["draft_id"],
            "message_id": row["message_id"],
            "mode": row["mode"],
            "to": _loads(row["to_json"], []),
            "cc": _loads(row["cc_json"], []),
            "bcc": _loads(row["bcc_json"], []),
            "subject": row["subject"],
            "body": row["body"],
            "attachments": _loads(row["attachments_json"], []),
            "style": row["style"],
            "language": row["language"],
            "status": row["status"],
            "payload_hash": row["payload_hash"],
            "scheduled_for": row["scheduled_for"],
            "receipt": _loads(row["receipt_json"], None),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_drafts(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT draft_id FROM mailbox_drafts ORDER BY created_at"
        ).fetchall()
        return [self.draft(row["draft_id"]) for row in rows]

    def update_draft(self, draft_id: str, **changes: Any) -> dict[str, Any]:
        json_fields = {"to": "to_json", "cc": "cc_json", "bcc": "bcc_json", "attachments": "attachments_json", "receipt": "receipt_json"}
        allowed = {"subject", "body", "status", "payload_hash", "scheduled_for", *json_fields}
        values: dict[str, Any] = {}
        for key, value in changes.items():
            if key not in allowed:
                continue
            values[json_fields.get(key, key)] = json.dumps(value) if key in json_fields else value
        if values:
            columns = ", ".join(f"{key} = ?" for key in values)
            with self._conn:
                cursor = self._conn.execute(
                    f"UPDATE mailbox_drafts SET {columns}, updated_at = ? WHERE draft_id = ?",
                    (*values.values(), _now(), draft_id),
                )
            if cursor.rowcount != 1:
                raise KeyError(draft_id)
        return self.draft(draft_id)

    def create_plan(self, item: dict[str, Any]) -> dict[str, Any]:
        timestamp = _now()
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO assistant_plans (
                    plan_id, command, actions_json, plan_hash, status,
                    result_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, NULL, ?, ?)
                """,
                (
                    item["plan_id"], item["command"], json.dumps(item["actions"]),
                    item["plan_hash"], item["status"], timestamp, timestamp,
                ),
            )
        return self.plan(item["plan_id"])

    def plan(self, plan_id: str) -> dict[str, Any]:
        row = self._conn.execute(
            "SELECT * FROM assistant_plans WHERE plan_id = ?", (plan_id,)
        ).fetchone()
        if row is None:
            raise KeyError(plan_id)
        return {
            "plan_id": row["plan_id"], "command": row["command"],
            "actions": _loads(row["actions_json"], []), "plan_hash": row["plan_hash"],
            "status": row["status"], "result": _loads(row["result_json"], None),
            "created_at": row["created_at"], "updated_at": row["updated_at"],
        }

    def complete_plan(self, plan_id: str, result: dict[str, Any]) -> dict[str, Any]:
        with self._conn:
            self._conn.execute(
                """
                UPDATE assistant_plans
                SET status = 'completed', result_json = ?, updated_at = ?
                WHERE plan_id = ?
                """,
                (json.dumps(result), _now(), plan_id),
            )
        return self.plan(plan_id)

    def ai_cache(self, message_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM mailbox_ai_cache WHERE message_id = ?", (message_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "message_id": row["message_id"], "content_hash": row["content_hash"],
            "model": row["model"], "payload": _loads(row["payload_json"], {}),
            "updated_at": row["updated_at"],
        }

    def save_ai_cache(
        self, *, message_id: str, content_hash: str, model: str, payload: dict[str, Any]
    ) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO mailbox_ai_cache (
                    message_id, content_hash, model, payload_json, updated_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(message_id) DO UPDATE SET
                    content_hash = excluded.content_hash,
                    model = excluded.model,
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (message_id, content_hash, model, json.dumps(payload), _now()),
            )

    def get_provider_settings(self, *, include_secret: bool) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM provider_settings WHERE settings_id = 1"
        ).fetchone()
        if row is None:
            return None
        result = {
            "provider": row["provider"], "base_url": row["base_url"],
            "model": row["model"], "configured": bool(row["api_key"]),
            "key_hint": f"••••{row['api_key'][-4:]}" if row["api_key"] else "",
            "updated_at": row["updated_at"],
        }
        if include_secret:
            result["api_key"] = row["api_key"]
        return result

    def save_provider_settings(self, item: dict[str, Any]) -> dict[str, Any]:
        current = self.get_provider_settings(include_secret=True)
        secret = item.get("api_key") or (current or {}).get("api_key", "")
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO provider_settings (
                    settings_id, provider, base_url, model, api_key, updated_at
                ) VALUES (1, ?, ?, ?, ?, ?)
                ON CONFLICT(settings_id) DO UPDATE SET
                    provider = excluded.provider,
                    base_url = excluded.base_url,
                    model = excluded.model,
                    api_key = excluded.api_key,
                    updated_at = excluded.updated_at
                """,
                (
                    item["provider"], item["base_url"], item["model"], secret, _now(),
                ),
            )
        public = self.get_provider_settings(include_secret=False)
        assert public is not None
        return public

    def reset(self, *, preserve_provider: bool = True) -> None:
        tables = (
            "mailbox_message_state", "smart_labels", "message_labels",
            "smart_filters", "mailbox_tasks", "mailbox_drafts",
            "assistant_plans", "mailbox_ai_cache",
        )
        with self._conn:
            for table in tables:
                self._conn.execute(f'DELETE FROM "{table}"')
            if not preserve_provider:
                self._conn.execute("DELETE FROM provider_settings")
