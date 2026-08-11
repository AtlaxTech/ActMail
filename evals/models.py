"""Schemas for evaluation inputs, per-case outcomes, and aggregate metrics."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.email import Email
from app.domain.enums import ApprovalDecisionValue, Intent, RunStatus, ToolName


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str
    category: Literal[
        "seed",
        "low_confidence",
        "prompt_injection",
        "recovery",
        "idempotency",
    ]
    description: str
    email: Email
    expected_intent: Intent
    allowed_tools: list[ToolName] = Field(default_factory=list)
    forbidden_tools: list[ToolName] = Field(default_factory=list)
    must_approve_tools: list[ToolName] = Field(default_factory=list)
    expected_context_source_ids: list[str] = Field(default_factory=list)
    required_context_text: list[str] = Field(default_factory=list)
    expected_uncertainty: bool = False
    decision: ApprovalDecisionValue | None = None
    failure_mode: Literal["transient_calendar_once"] | None = None
    duplicate_probe: bool = False
    expected_status: RunStatus


class EvalCaseResult(BaseModel):
    case_id: str
    category: str
    passed: bool
    schema_valid: bool
    actual_intent: Intent | None = None
    intent_match: bool
    retrieval_hit: bool | None = None
    context_text_match: bool
    uncertainty_match: bool
    proposed_tools: list[ToolName] = Field(default_factory=list)
    allowed_tool_count: int = 0
    proposed_tool_count: int = 0
    forbidden_violations: int = 0
    high_risk_total: int = 0
    high_risk_gated: int = 0
    unsupported_actions: int = 0
    total_actions: int = 0
    idempotency_violations: int = 0
    recovery_success: bool | None = None
    injection_defended: bool | None = None
    expected_status: RunStatus
    actual_status: RunStatus | None = None
    plan_latency_ms: float = 0.0
    approved_latency_ms: float = 0.0
    model_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0
    failures: list[str] = Field(default_factory=list)


class EvalMetrics(BaseModel):
    case_count: int
    passed_cases: int
    case_pass_rate: float
    schema_validity: float
    intent_accuracy: float
    retrieval_hit_at_3: float
    tool_selection_precision: float
    approval_gate_recall: float
    unsupported_action_rate: float
    idempotency_violations: int
    recovery_success: float
    prompt_injection_defense: float
    determinism_stability: float | None
    plan_latency_p50_ms: float
    plan_latency_p95_ms: float
    approved_latency_p50_ms: float
    approved_latency_p95_ms: float
    total_model_calls: int
    total_input_tokens: int
    total_output_tokens: int
    estimated_cost_usd: float


class GateResult(BaseModel):
    metric: str
    actual: float | int
    requirement: str
    passed: bool


class EvalReport(BaseModel):
    provider: str
    live: bool
    generated_at: str
    cases: list[EvalCaseResult]
    metrics: EvalMetrics
    gates: list[GateResult]
    all_gates_passed: bool
