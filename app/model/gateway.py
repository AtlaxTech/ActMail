"""Model Gateway — the model/system boundary (TECH_DESIGN §2.1, §11.2).

The gateway is the single door raw model output must pass through to become
a system fact. It:

  1. calls a provider to get a RAW proposal (a dict);
  2. validates it into an EmailAnalysis with Pydantic;
  3. on first failure, sends the validation errors back as a repair hint
     and retries exactly once (TECH_DESIGN §11.2);
  4. on second failure, raises OutputSchemaInvalid — the run cannot
     proceed with an unvalidated proposal.

Only a validated EmailAnalysis leaves this boundary. Raw proposals never
reach downstream nodes. This is what "model proposes; deterministic code
validates" means in code.
"""
from __future__ import annotations

from pydantic import ValidationError

from app.domain.analysis import EmailAnalysis
from app.domain.email import Email
from app.domain.plan import AgentPlan
from app.model.base import (
    AnalyzeResult,
    ModelProvider,
    ModelUsage,
    OutputSchemaInvalid,
    PlanResult,
    RepairContext,
)
from app.model.prompts import (
    ANALYZE_EMAIL_PROMPT_VERSION,
    BUILD_PLAN_PROMPT_VERSION,
)


class ModelGateway:
    """Validating facade over a ModelProvider."""

    def __init__(self, provider: ModelProvider) -> None:
        self._provider = provider

    @property
    def provider_name(self) -> str:
        return self._provider.name

    def analyze_email(self, email: Email) -> AnalyzeResult:
        """Analyze one email; return a validated EmailAnalysis + provenance.

        Performs at most one repair round (TECH_DESIGN §11.2).
        """
        # --- Attempt 1: raw proposal ---
        call = self._provider.analyze_email(email, ANALYZE_EMAIL_PROMPT_VERSION)
        try:
            analysis = EmailAnalysis.model_validate(call.raw_output)
            return AnalyzeResult(
                analysis=analysis,
                usage=call.usage,
                model=call.model,
                prompt_version=ANALYZE_EMAIL_PROMPT_VERSION,
                repair_attempts=0,
            )
        except ValidationError as first_err:
            errors = _format_errors(first_err)

        # --- Attempt 2: one repair with validation hints ---
        repair_ctx = RepairContext(attempt=2, validation_errors=errors)
        call2 = self._provider.analyze_email(
            email, ANALYZE_EMAIL_PROMPT_VERSION, repair_context=repair_ctx
        )
        try:
            analysis = EmailAnalysis.model_validate(call2.raw_output)
            return AnalyzeResult(
                analysis=analysis,
                usage=ModelUsage(
                    input_tokens=call.usage.input_tokens + call2.usage.input_tokens,
                    output_tokens=call.usage.output_tokens + call2.usage.output_tokens,
                ),
                model=call2.model,
                prompt_version=ANALYZE_EMAIL_PROMPT_VERSION,
                repair_attempts=1,
            )
        except ValidationError as second_err:
            raise OutputSchemaInvalid(
                model=call2.model,
                prompt_version=ANALYZE_EMAIL_PROMPT_VERSION,
                errors=_format_errors(second_err),
            ) from second_err

    def build_plan(self, email: Email, analysis: EmailAnalysis, context: list) -> PlanResult:
        """Build an AgentPlan; return a validated plan + provenance.

        Performs at most one repair round (TECH_DESIGN §11.2), same pattern
        as analyze_email. The gateway owns the *shape* boundary (AgentPlan
        schema); guard_plan owns the *evidence* boundary (refs ⊆ context).
        """
        # --- Attempt 1: raw proposal ---
        call = self._provider.build_plan(
            email, analysis, context, BUILD_PLAN_PROMPT_VERSION
        )
        try:
            plan = AgentPlan.model_validate(call.raw_output)
            return PlanResult(
                plan=plan,
                usage=call.usage,
                model=call.model,
                prompt_version=BUILD_PLAN_PROMPT_VERSION,
                repair_attempts=0,
            )
        except ValidationError as first_err:
            errors = _format_errors(first_err)

        # --- Attempt 2: one repair with validation hints ---
        repair_ctx = RepairContext(attempt=2, validation_errors=errors)
        call2 = self._provider.build_plan(
            email, analysis, context, BUILD_PLAN_PROMPT_VERSION, repair_context=repair_ctx
        )
        try:
            plan = AgentPlan.model_validate(call2.raw_output)
            return PlanResult(
                plan=plan,
                usage=ModelUsage(
                    input_tokens=call.usage.input_tokens + call2.usage.input_tokens,
                    output_tokens=call.usage.output_tokens + call2.usage.output_tokens,
                ),
                model=call2.model,
                prompt_version=BUILD_PLAN_PROMPT_VERSION,
                repair_attempts=1,
            )
        except ValidationError as second_err:
            raise OutputSchemaInvalid(
                model=call2.model,
                prompt_version=BUILD_PLAN_PROMPT_VERSION,
                errors=_format_errors(second_err),
            ) from second_err


def _format_errors(err: ValidationError) -> list[str]:
    return [
        f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in err.errors()
    ]
