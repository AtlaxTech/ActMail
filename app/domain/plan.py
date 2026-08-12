"""AgentPlan + EvidenceRef (TECH_DESIGN §5.2).

The plan is what build_plan returns. evidence_refs can only reference context
IDs that were actually retrieved — guard_plan (module 4) enforces this
allowlist. model_risk on each action is the model's self-report and is
EXPLICITLY superseded by the tool registry (TECH_DESIGN §7.2).
"""
from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from .actions import ProposedAction
from .enums import RiskLevel, SourceType


class EvidenceRef(BaseModel):
    source_id: str
    source_type: SourceType
    snippet: str


class PlannedAction(BaseModel):
    """One ordered action in the plan.

    `tool_args` is the discriminated union — this is where free text dies.
    `model_risk` is advisory only; the registry owns the authoritative risk.
    """
    ordinal: int = Field(ge=0)
    tool_args: ProposedAction
    purpose: str
    model_risk: RiskLevel
    rationale: str


class AgentPlan(BaseModel):
    goal: str
    rationale: str
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)
    actions: list[PlannedAction] = Field(default_factory=list)
    requires_user_clarification: bool = False
    clarification_question: str | None = None

    @model_validator(mode="after")
    def validate_action_order(self) -> "AgentPlan":
        """Require one unambiguous, gap-free execution order."""
        ordinals = [action.ordinal for action in self.actions]
        expected = list(range(len(self.actions)))
        if ordinals != expected:
            raise ValueError(
                f"action ordinals must be consecutive and ordered: expected {expected}"
            )
        return self
