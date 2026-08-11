"""Evidence allowlist guard (TECH_DESIGN §10.2 step 6).

The plan's evidence_refs may ONLY reference source_ids that were
actually retrieved. A fabricated ref (source_id not in the retrieved
allowlist) is rejected. This is the guard behind the module 3 stop
evidence "fake ref 被 guard".
"""
from __future__ import annotations

from dataclasses import dataclass

from app.domain.context import ContextHit
from app.domain.plan import EvidenceRef


@dataclass(frozen=True)
class GuardResult:
    ok: bool
    violated_refs: list[str]  # source_ids that were not in the allowlist


def check_evidence_refs(
    evidence_refs: list[EvidenceRef],
    context_hits: list[ContextHit],
) -> GuardResult:
    """Reject evidence_refs whose source_id is not in the retrieved allowlist."""
    allowed = {hit.source_id for hit in context_hits}
    violated = [
        ref.source_id for ref in evidence_refs
        if ref.source_id not in allowed
    ]
    return GuardResult(ok=len(violated) == 0, violated_refs=violated)
