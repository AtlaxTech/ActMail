"""Context & memory domain types (TECH_DESIGN §5.3, §9.2, §10).

ContextHit = one retrieved chunk returned to the workflow.
MemoryCandidate = a user-confirmed preference persisted across runs.
Both are pure domain types — no LanceDB import here (TECH_DESIGN §4:
domain imports no frameworks or adapters).
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from .enums import SourceType


class ContextHit(BaseModel):
    """One retrieved context chunk (TECH_DESIGN §10.2).

    Returned by retrieve_context. `source_id` is what evidence_refs in
    AgentPlan may reference — the evidence guard rejects refs whose
    source_id is not in the retrieved allowlist.
    """
    source_id: str
    source_type: SourceType
    title: str
    snippet: str
    score: float = Field(ge=0.0, le=1.0)
    metadata: dict[str, str] = Field(default_factory=dict)


class MemoryCandidate(BaseModel):
    """A user-confirmed long-term preference (TECH_DESIGN §9.2).

    Persisted to user_memories only after explicit user confirmation.
    `content_hash` makes persist_confirmed_memory idempotent — replaying
    the same confirmation does not create duplicate memories.
    """
    memory_id: str
    user_id: str
    content: str
    content_hash: str
    confirmed_at: str
