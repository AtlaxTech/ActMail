"""ProposedAction discriminated union (TECH_DESIGN §5.2, §7.1).

This is the core schema boundary that stops free-text / invented tools from
reaching the execution layer. Each tool has its own args model tagged by a
Literal tool name; Pydantic's discriminated union dispatches on `tool` and
rejects:

- unknown tool names (not in the union),
- missing required params,
- params that fail field constraints,
- extra fields the tool does not accept.

The model can only PROPOSE one of these shapes. Deterministic code later
overlays the registry risk (TECH_DESIGN §7.2) — model_risk here is for
explanation only.
"""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field


class _ToolArgs(BaseModel):
    """Base: every tool args model carries a Literal tool discriminator."""
    model_config = ConfigDict(extra="forbid")


class MailSaveDraftArgs(_ToolArgs):
    tool: Literal["mail.save_draft"] = "mail.save_draft"
    to: list[str] = Field(min_length=1)
    subject: str
    body: str


class CalendarFindSlotsArgs(_ToolArgs):
    tool: Literal["calendar.find_slots"] = "calendar.find_slots"
    duration_minutes: int = Field(ge=15, le=120)
    participants: list[str] = Field(default_factory=list)
    window_days: int = Field(default=7, ge=1, le=30)


class TaskCreateArgs(_ToolArgs):
    tool: Literal["task.create"] = "task.create"
    title: str
    due: str | None = None


class MailSendArgs(_ToolArgs):
    tool: Literal["mail.send"] = "mail.send"
    to: list[str] = Field(min_length=1)
    subject: str
    body: str


class CalendarCreateEventArgs(_ToolArgs):
    tool: Literal["calendar.create_event"] = "calendar.create_event"
    title: str
    start: str  # ISO-8601 datetime string; validated at execution layer
    end: str
    participants: list[str] = Field(default_factory=list)


ProposedAction = Annotated[
    Union[
        MailSaveDraftArgs,
        CalendarFindSlotsArgs,
        TaskCreateArgs,
        MailSendArgs,
        CalendarCreateEventArgs,
    ],
    Field(discriminator="tool"),
]
