"""Explicit checkpoint deserialization allowlist for ActMail domain values.

LangGraph can serialize our Pydantic models and string enums, but permissive
deserialization of arbitrary import paths is unsafe and is being deprecated.
This list is deliberately concrete: adding a new state type requires an
intentional review here instead of silently allowing every Python module.
"""
from __future__ import annotations

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer


ALLOWED_CHECKPOINT_TYPES = [
    ("app.domain.actions", "MailSaveDraftArgs"),
    ("app.domain.actions", "CalendarFindSlotsArgs"),
    ("app.domain.actions", "TaskCreateArgs"),
    ("app.domain.actions", "MailSendArgs"),
    ("app.domain.actions", "CalendarCreateEventArgs"),
    ("app.domain.analysis", "EmailAnalysis"),
    ("app.domain.approval", "ApprovalAction"),
    ("app.domain.approval", "ApprovalRequest"),
    ("app.domain.approval", "ApprovalDecision"),
    ("app.domain.context", "ContextHit"),
    ("app.domain.context", "MemoryCandidate"),
    ("app.domain.email", "Email"),
    ("app.domain.email", "EmailEntities"),
    ("app.domain.enums", "RunStatus"),
    ("app.domain.enums", "ActionStatus"),
    ("app.domain.enums", "RiskLevel"),
    ("app.domain.enums", "ToolName"),
    ("app.domain.enums", "Intent"),
    ("app.domain.enums", "Priority"),
    ("app.domain.enums", "SourceType"),
    ("app.domain.enums", "ApprovalStatus"),
    ("app.domain.enums", "ApprovalDecisionValue"),
    ("app.domain.plan", "EvidenceRef"),
    ("app.domain.plan", "PlannedAction"),
    ("app.domain.plan", "AgentPlan"),
    ("app.domain.run", "ActionResult"),
    ("app.domain.run", "RunError"),
    ("app.domain.run", "UsageSummary"),
]


def checkpoint_serializer() -> JsonPlusSerializer:
    return JsonPlusSerializer(
        allowed_msgpack_modules=ALLOWED_CHECKPOINT_TYPES,
        pickle_fallback=False,
    )
