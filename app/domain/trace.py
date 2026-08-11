"""Queryable run and trace projections used by the API and demo UI.

LangGraph checkpoints answer "where can execution resume?".  These models
answer a different question: "what may a human safely inspect?".  Keeping the
two concerns separate avoids turning an internal checkpoint blob into a public
API contract.
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from .enums import RunStatus


class TraceEvent(BaseModel):
    event_id: str
    run_id: str
    sequence: int = Field(ge=1)
    node: str
    event_type: str
    status: str
    started_at: datetime
    ended_at: datetime
    duration_ms: float = Field(ge=0.0)
    details: dict = Field(default_factory=dict)


class RunProjection(BaseModel):
    run_id: str
    thread_id: str
    user_id: str
    email_id: str
    status: RunStatus
    state: dict
    created_at: datetime
    updated_at: datetime


class RunSummary(BaseModel):
    run_id: str
    total_duration_ms: float = Field(ge=0.0)
    node_count: int = Field(ge=0)
    model_calls: int = Field(ge=0)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    retry_count: int = Field(ge=0)
    estimated_cost_usd: float = Field(ge=0.0)
