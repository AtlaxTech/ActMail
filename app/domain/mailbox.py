"""Domain contracts for the AI-native mailbox demo.

The existing LangGraph workflow owns grounded planning and governed external
effects.  These models describe the surrounding mailbox product: smart
labels, drafts, task state, filters, provider settings, and assistant plans.
They deliberately contain no FastAPI, SQLite, or model-provider imports.
"""
from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _validate_recipients(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    for value in values:
        address = value.strip().lower()
        if not address or "@" not in address or any(ch.isspace() for ch in address):
            raise ValueError("recipient must be a valid email address")
        if address not in cleaned:
            cleaned.append(address)
    return cleaned


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ComposeMode(StrEnum):
    COMPOSE = "compose"
    REPLY = "reply"
    REPLY_ALL = "reply_all"
    FORWARD = "forward"


class DraftOperation(StrEnum):
    GENERATE = "generate"
    LONGER = "longer"
    SHORTER = "shorter"
    REWRITE = "rewrite"
    GRAMMAR = "grammar"


class TaskStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    WAITING = "waiting"
    SCHEDULED = "scheduled"
    DONE = "done"


class TaskPriority(StrEnum):
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class FilterAction(StrEnum):
    MARK_READ = "mark_read"
    STAR = "star"
    ARCHIVE = "archive"
    SNOOZE = "snooze"
    APPLY_LABEL = "apply_label"


class MailProvider(StrEnum):
    GMAIL = "Gmail"
    OUTLOOK = "Outlook"
    ICLOUD = "iCloud"
    YAHOO = "Yahoo"
    QQ_MAIL = "QQ Mail"


class MailAccountCreate(StrictModel):
    provider: MailProvider
    display_name: str = Field(min_length=2, max_length=64)
    email: str = Field(min_length=3, max_length=254)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or any(character.isspace() for character in cleaned):
            raise ValueError("account email must be a valid email address")
        return cleaned


class DraftCommand(StrictModel):
    email_id: str | None = Field(default=None, max_length=128)
    mode: ComposeMode = ComposeMode.COMPOSE
    intent: str = Field(default="", max_length=1200)
    style: str = Field(default="professional", min_length=1, max_length=80)
    language: str = Field(default="English", min_length=1, max_length=40)
    operation: DraftOperation = DraftOperation.GENERATE
    current_body: str = Field(default="", max_length=12000)
    selected_text: str = Field(default="", max_length=4000)
    to: list[str] = Field(default_factory=list, max_length=30)
    cc: list[str] = Field(default_factory=list, max_length=30)
    bcc: list[str] = Field(default_factory=list, max_length=30)
    subject: str = Field(default="", max_length=240)
    attachments: list[str] = Field(default_factory=list, max_length=12)
    signature: str = Field(default="Best,\nAtlax Tech", max_length=500)

    @field_validator("to", "cc", "bcc")
    @classmethod
    def validate_recipients(cls, values: list[str]) -> list[str]:
        return _validate_recipients(values)


class DraftUpdate(StrictModel):
    to: list[str] = Field(default_factory=list, max_length=30)
    cc: list[str] = Field(default_factory=list, max_length=30)
    bcc: list[str] = Field(default_factory=list, max_length=30)
    subject: str = Field(min_length=1, max_length=240)
    body: str = Field(min_length=1, max_length=12000)
    attachments: list[str] = Field(default_factory=list, max_length=12)
    scheduled_for: datetime | None = None

    @field_validator("to", "cc", "bcc")
    @classmethod
    def validate_recipients(cls, values: list[str]) -> list[str]:
        return _validate_recipients(values)


class DraftCreate(DraftUpdate):
    email_id: str | None = Field(default=None, max_length=128)
    mode: ComposeMode = ComposeMode.COMPOSE
    style: str = Field(default="professional", min_length=1, max_length=80)
    language: str = Field(default="English", min_length=1, max_length=40)


class SendDecision(StrictModel):
    payload_hash: str = Field(min_length=64, max_length=64)
    decision: str = Field(pattern="^(approve|reject)$")


class SmartLabelCreate(StrictModel):
    name: str = Field(min_length=1, max_length=32)
    prompt: str = Field(min_length=3, max_length=400)
    color: str = Field(default="#878a8c", pattern=r"^#[0-9a-fA-F]{6}$")
    apply_recent: bool = False


class SmartLabelUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=32)
    prompt: str | None = Field(default=None, min_length=3, max_length=400)
    color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    apply_recent: bool = False


class MessageTagCommand(StrictModel):
    label_id: str = Field(min_length=1, max_length=80)
    applied: bool = True


class MessageAskCommand(StrictModel):
    question: str = Field(min_length=2, max_length=800)


class SnoozeCommand(StrictModel):
    until: datetime | None = None


class TaskCreate(StrictModel):
    title: str = Field(min_length=1, max_length=240)
    message_id: str | None = Field(default=None, max_length=128)
    due_at: datetime | None = None
    status: TaskStatus = TaskStatus.OPEN
    priority: TaskPriority = TaskPriority.NONE
    notes: str = Field(default="", max_length=2000)
    flagged: bool = False
    list_name: str = Field(default="Inbox", min_length=1, max_length=48)


class TaskUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    due_at: datetime | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    notes: str | None = Field(default=None, max_length=2000)
    flagged: bool | None = None
    list_name: str | None = Field(default=None, min_length=1, max_length=48)

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("at least one task field must be supplied")
        return self


class SmartFilterCreate(StrictModel):
    name: str = Field(min_length=1, max_length=64)
    prompt: str = Field(min_length=3, max_length=500)
    action: FilterAction
    action_value: str | None = Field(default=None, max_length=128)
    enabled: bool = True
    apply_now: bool = False


class SmartFilterUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    prompt: str | None = Field(default=None, min_length=3, max_length=500)
    action: FilterAction | None = None
    action_value: str | None = Field(default=None, max_length=128)
    enabled: bool | None = None
    apply_now: bool = False


class ByokUpdate(StrictModel):
    provider: str = Field(min_length=1, max_length=80)
    base_url: str = Field(default="", max_length=500)
    model: str = Field(min_length=1, max_length=160)
    api_key: str = Field(default="", max_length=500)


class AssistantPlanCommand(StrictModel):
    command: str = Field(min_length=3, max_length=800)


class AssistantExecuteCommand(StrictModel):
    plan_hash: str = Field(min_length=64, max_length=64)
