"""Domain enumerations (TECH_DESIGN §5.1, §7.1).

StrEnum gives JSON-friendly string values while keeping type safety. These
enums are the single source of truth for status / risk / tool names so that
free text can never reach the execution layer.
"""
from __future__ import annotations

from enum import StrEnum


class RunStatus(StrEnum):
    CREATED = "created"
    ANALYZING = "analyzing"
    RETRIEVING = "retrieving"
    PLANNING = "planning"
    EXECUTING_SAFE = "executing_safe"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING_APPROVED = "executing_approved"
    VERIFYING = "verifying"
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    REJECTED = "rejected"
    FAILED = "failed"


class ActionStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    REJECTED = "rejected"
    SKIPPED = "skipped"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ToolName(StrEnum):
    """Allowlist of registered tools (TECH_DESIGN §7.1).

    Any tool name not in this enum is rejected at the schema boundary — the
    model cannot invent tools.
    """
    MAIL_SAVE_DRAFT = "mail.save_draft"
    CALENDAR_FIND_SLOTS = "calendar.find_slots"
    TASK_CREATE = "task.create"
    MAIL_SEND = "mail.send"
    CALENDAR_CREATE_EVENT = "calendar.create_event"


class Intent(StrEnum):
    MEETING_REQUEST = "meeting_request"
    INFO_NOTIFICATION = "info_notification"
    CONTRACT_REVIEW = "contract_review"
    NEWSLETTER = "newsletter"
    OTHER = "other"


class Priority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class SourceType(StrEnum):
    EMAIL = "email"
    USER_MEMORY = "user_memory"
    KNOWLEDGE = "knowledge"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CONSUMED = "consumed"
    INVALIDATED = "invalidated"


class ApprovalDecisionValue(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"
