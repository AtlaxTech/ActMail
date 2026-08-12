"""Run-level types: action results, errors, usage (TECH_DESIGN §5.3, §14.1).

These are the state fragments the graph threads through nodes. They are
deliberately small and serializable so LangGraph can checkpoint them.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from .enums import ActionStatus, ToolName


class ActionResult(BaseModel):
    """Outcome of executing one PlannedAction.

    `receipt` holds the tool's verifiable return (e.g. draft_id, message_id).
    For safe tools it is a mock side effect; for approved tools (module 5)
    it will be the real external receipt. `error` is set when status=FAILED.
    """
    action_id: str
    ordinal: int
    tool: ToolName
    status: ActionStatus
    receipt: dict | None = None
    error: str | None = None
    error_code: str | None = None
    retryable: bool = False
    idempotency_key: str | None = None
    attempt: int = Field(default=0, ge=0)
    deduplicated: bool = False


class RunError(BaseModel):
    """A non-fatal error captured during a node (TECH_DESIGN §5.3).

    The graph records errors instead of crashing so `finalize` can emit a
    PARTIAL status with a full timeline. Fatal errors raise and set FAILED.
    """
    node: str
    code: str
    message: str


class UsageSummary(BaseModel):
    """Accumulated token/cost accounting across all model calls (§14.1)."""
    input_tokens: int = 0
    output_tokens: int = 0
    model_calls: int = 0
    estimated_cost_usd: float = 0.0

    def add(self, input_tokens: int, output_tokens: int) -> None:
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.model_calls += 1
