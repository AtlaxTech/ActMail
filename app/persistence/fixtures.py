"""Read-only fixture email repository for the local demo."""
from __future__ import annotations

import json
from pathlib import Path

from app.domain.email import Email, EmailSummary


DEFAULT_EMAIL_FIXTURE = (
    Path(__file__).resolve().parents[2] / "data" / "fixtures" / "emails.json"
)


class EmailNotFound(KeyError):
    pass


class FixtureEmailRepository:
    def __init__(self, fixture_path: str | Path = DEFAULT_EMAIL_FIXTURE) -> None:
        payload = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
        self._emails = {
            item["id"]: Email.model_validate(item)
            for item in payload["emails"]
        }
        self._priority_hints = {
            item["id"]: item.get("initial_priority_hint")
            for item in payload["emails"]
        }

    def get(self, email_id: str) -> Email:
        try:
            return self._emails[email_id]
        except KeyError as exc:
            raise EmailNotFound(email_id) from exc

    def list(self) -> list[EmailSummary]:
        return [
            EmailSummary(
                id=email.id,
                account_id=email.account_id,
                sender=email.sender,
                subject=email.subject,
                received_at=email.received_at,
                initial_priority_hint=self._priority_hints[email.id],
            )
            for email in sorted(
                self._emails.values(),
                key=lambda item: item.received_at,
                reverse=True,
            )
        ]
