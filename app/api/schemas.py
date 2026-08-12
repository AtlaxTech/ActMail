"""HTTP request and error contracts."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.bootstrap import DEFAULT_USER_ID
from app.domain.enums import ApprovalDecisionValue


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateRunRequest(StrictRequest):
    email_id: str = Field(min_length=1, max_length=128)
    user_id: str = Field(default=DEFAULT_USER_ID, min_length=1, max_length=128)


class DecisionRequest(StrictRequest):
    approval_id: str = Field(min_length=1, max_length=128)
    payload_hash: str = Field(min_length=64, max_length=64)
    decision: ApprovalDecisionValue


class ConfirmMemoryRequest(StrictRequest):
    user_id: str = Field(default=DEFAULT_USER_ID, min_length=1, max_length=128)
    content: str = Field(min_length=1, max_length=500)


class MailboxStateRequest(StrictRequest):
    unread: bool | None = None
    starred: bool | None = None
    archived: bool | None = None


class ApiErrorBody(BaseModel):
    code: str
    message: str
    retryable: bool = False
    run_id: str | None = None


class ApiErrorEnvelope(BaseModel):
    error: ApiErrorBody
