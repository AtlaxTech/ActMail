"""Exact-payload approval contracts (PRD FR-5, TECH_DESIGN §7.3).

An approval is not a vague "yes, let the agent continue".  It is a grant
for one run and one canonical batch of high-risk tool payloads.  The hash is
the stable identity of that batch: if any recipient, body, participant, time,
or timezone changes, the hash changes and the old approval no longer matches.
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from .enums import (
    ApprovalDecisionValue,
    ApprovalStatus,
    RiskLevel,
    ToolName,
)


class ApprovalAction(BaseModel):
    action_id: str
    ordinal: int = Field(ge=0)
    tool: ToolName
    args: dict
    risk: RiskLevel
    purpose: str


class ApprovalRequest(BaseModel):
    approval_id: str
    run_id: str
    payload_hash: str = Field(min_length=64, max_length=64)
    actions: list[ApprovalAction] = Field(min_length=1)
    created_at: datetime
    status: ApprovalStatus = ApprovalStatus.PENDING


class ApprovalDecision(BaseModel):
    approval_id: str
    run_id: str
    payload_hash: str = Field(min_length=64, max_length=64)
    decision: ApprovalDecisionValue
    decided_at: datetime
