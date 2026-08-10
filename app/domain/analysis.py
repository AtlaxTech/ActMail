"""Model output contract: EmailAnalysis (TECH_DESIGN §5.2).

This is what the model is ALLOWED to return from the analyze_email node.
Pydantic validates it; free-text analysis can never bypass this schema to
reach downstream nodes.
"""
from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from .email import EmailEntities
from .enums import Intent, Priority


class EmailAnalysis(BaseModel):
    intent: Intent
    priority: Priority
    summary: str
    entities: EmailEntities = Field(default_factory=EmailEntities)
    retrieval_query: str
    confidence: float = Field(ge=0.0, le=1.0)
    uncertainties: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _low_confidence_must_flag_uncertainty(self) -> "EmailAnalysis":
        """If confidence is low, the model must surface at least one
        uncertainty — it cannot silently pretend to know (AC-8)."""
        if self.confidence < 0.5 and not self.uncertainties:
            raise ValueError(
                "low confidence (<0.5) requires at least one uncertainty; "
                "the model may not fabricate certainty"
            )
        return self
