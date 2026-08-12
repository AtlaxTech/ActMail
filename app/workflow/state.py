"""LangGraph run state (TECH_DESIGN §5.3).

TypedDict — LangGraph serializes this for checkpointing. Only serializable
small objects live here; no DB connections or SDK clients (TECH_DESIGN §5.3
"状态只保存可序列化的小对象和引用").
"""
from __future__ import annotations

from typing import TypedDict

from app.domain.analysis import EmailAnalysis
from app.domain.approval import ApprovalDecision, ApprovalRequest
from app.domain.context import ContextHit, MemoryCandidate
from app.domain.email import Email
from app.domain.enums import RunStatus
from app.domain.plan import AgentPlan
from app.domain.run import ActionResult, RunError, UsageSummary


class RunState(TypedDict, total=False):
    """Threaded through every node. `total=False` so nodes return partial updates."""
    run_id: str
    thread_id: str
    user_id: str
    email_id: str
    email: Email
    analysis: EmailAnalysis | None
    context_hits: list[ContextHit]
    plan: AgentPlan | None
    plan_denied_reason: str | None
    action_results: list[ActionResult]
    pending_approval: ApprovalRequest | None
    approval_decision: ApprovalDecision | None
    confirmed_memory: list[MemoryCandidate]
    errors: list[RunError]
    status: RunStatus
    usage: UsageSummary
