"""Provider abstraction and model-boundary types (TECH_DESIGN §2.1, §3.1, §11.2).

Key idea — model proposal vs system fact:
  A provider returns a *raw* dict (the model's proposal). That dict may be
  malformed. The gateway validates it into an EmailAnalysis (a system fact).
  Downstream nodes only ever see validated facts, never raw proposals.
"""
from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field

from app.domain.email import Email


class ModelUsage(BaseModel):
    """Token accounting for one model call (TECH_DESIGN §14.1)."""
    input_tokens: int = 0
    output_tokens: int = 0


class ModelCallResult(BaseModel):
    """Raw output from a provider, BEFORE schema validation.

    `raw_output` is the model's proposal — it may be missing fields, hold
    illegal enum values, or carry extra keys. The gateway is what turns it
    into a system fact.
    """
    raw_output: dict
    usage: ModelUsage = Field(default_factory=ModelUsage)
    model: str


class AnalyzeResult(BaseModel):
    """Validated analysis + provenance, returned by the gateway.

    `analysis` has passed schema validation: it is a system fact.
    `repair_attempts` records whether a repair round was needed (TECH_DESIGN §11.2).
    """
    analysis: "EmailAnalysis"  # noqa: F821 — forward ref resolved at runtime
    usage: ModelUsage
    model: str
    prompt_version: str
    repair_attempts: int = 0


class PlanResult(BaseModel):
    """Validated AgentPlan + provenance, returned by the gateway (TECH_DESIGN §6.2).

    `plan` has passed schema validation: it is a system fact. The plan's
    evidence_refs are checked against retrieved context in guard_plan (module
    4), not here — the gateway only owns the *shape* boundary, guard_plan
    owns the *evidence* boundary.
    """
    plan: "AgentPlan"  # noqa: F821 — forward ref resolved at runtime
    usage: ModelUsage
    model: str
    prompt_version: str
    repair_attempts: int = 0


class RepairContext(BaseModel):
    """Hints passed to a provider on a repair call (TECH_DESIGN §11.2).

    Carries the validation errors from the failed attempt so the model can
    correct its output instead of guessing again blindly.
    """
    attempt: int
    validation_errors: list[str]


class OutputSchemaInvalid(Exception):
    """Raised when model output fails schema validation twice (TECH_DESIGN §11.2).

    First failure -> one repair round. Second failure -> this exception ->
    run status FAILED / OUTPUT_SCHEMA_INVALID. The pipeline never continues
    with an unvalidated proposal.
    """

    def __init__(self, model: str, prompt_version: str, errors: list[str]) -> None:
        self.model = model
        self.prompt_version = prompt_version
        self.errors = errors
        super().__init__(
            f"model {model!r} prompt {prompt_version!r} failed schema validation "
            f"after one repair attempt; last errors: {errors}"
        )


class ModelProvider(Protocol):
    """Provider abstraction (TECH_DESIGN §3.1).

    FakeModel and LiveModel both satisfy this protocol. Business code
    depends on the protocol, not a concrete provider — so the same
    pipeline runs deterministically under FakeModel (tests/evals) and
    under LiveModel (real provider) with no code changes downstream.
    """

    name: str

    def analyze_email(
        self,
        email: Email,
        prompt_version: str,
        *,
        repair_context: RepairContext | None = None,
    ) -> ModelCallResult:
        """Return raw model output for the analyze_email task.

        When `repair_context` is not None, this is a repair call: the
        provider should feed the validation errors back to the model so
        it can correct its output (TECH_DESIGN §11.2).
        """
        ...

    def build_plan(
        self,
        email: Email,
        analysis: "EmailAnalysis",
        context: list,
        prompt_version: str,
        *,
        repair_context: RepairContext | None = None,
    ) -> ModelCallResult:
        """Return raw model output for the build_plan task (TECH_DESIGN §6.2).

        Second and final model call: produces an ordered, evidence-grounded
        AgentPlan. `context` is the list of retrieved ContextHit objects.
        repair_context behaves the same as analyze_email.
        """
        ...


# Resolve forward references now that domain types are importable.
from app.domain.analysis import EmailAnalysis  # noqa: E402
from app.domain.plan import AgentPlan  # noqa: E402

AnalyzeResult.model_rebuild()
PlanResult.model_rebuild()
