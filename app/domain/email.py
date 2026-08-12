"""Email domain models (PRD §5, TECH_DESIGN §5).

Emails are UNTRUSTED input (TECH_DESIGN §11.1, §16). These models only
describe structure — they do not interpret intent (that is the model's job,
constrained by EmailAnalysis).
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from .enums import Priority


class EmailEntities(BaseModel):
    """Structured entities extracted from an email body.

    All fields are optional: the model must not fabricate entities that the
    email does not actually contain (AC-2, AC-8).
    """
    people: list[str] = Field(default_factory=list)
    project: str | None = None
    deadline: str | None = None
    meeting_window: str | None = None


class Email(BaseModel):
    id: str
    account_id: str = Field(default="gmail", min_length=1, max_length=80)
    sender: str
    recipients: list[str] = Field(default_factory=list)
    subject: str
    body: str
    received_at: datetime


class EmailSummary(BaseModel):
    """Projection of Email for the inbox list (FR-1)."""
    id: str
    account_id: str = Field(default="gmail", min_length=1, max_length=80)
    sender: str
    subject: str
    received_at: datetime
    unread: bool = True
    initial_priority_hint: Priority | None = None
