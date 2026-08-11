"""Deterministic FakeModel (TECH_DESIGN §3.1, §18: "fake 必须工作").

No network, no SDK. Routes by email id to a fixed proposal so tests and
evals are reproducible (NFR-2: 5 runs, identical results). This is the
model double for the whole pipeline.

FakeModel always returns a schema-valid proposal. The repair path is
exercised by a separate broken-provider test double, not here — a
deterministic double that sometimes fails would defeat NFR-2.
"""
from __future__ import annotations

from app.domain.email import Email
from app.model.base import ModelCallResult, ModelProvider, ModelUsage, RepairContext

_FAKE_USAGE = ModelUsage(input_tokens=120, output_tokens=80)


def _proposal_for(email: Email) -> dict:
    """Fixed proposal per fixture (PRD §5 seed scenarios)."""
    eid = email.id
    if eid == "email-alpha-review":
        return {
            "intent": "meeting_request",
            "priority": "high",
            "summary": (
                "Dana requests a 30-minute Project Alpha review next Tuesday or "
                "Wednesday afternoon with Dana, Sam, and the QA lead, before the "
                "Friday milestone."
            ),
            "entities": {
                "people": ["Dana", "Sam", "QA lead"],
                "project": "Project Alpha",
                "deadline": "Friday milestone",
                "meeting_window": "next Tuesday or Wednesday afternoon",
            },
            "retrieval_query": (
                "Project Alpha integration test results; default meeting duration; "
                "working hours"
            ),
            "confidence": 0.82,
            "uncertainties": [],
        }
    if eid == "email-hr-policy":
        return {
            "intent": "info_notification",
            "priority": "normal",
            "summary": (
                "HR announces an updated remote work policy: core hours unchanged, "
                "documentation day moves to Wednesday, two in-office days per month. "
                "No action required."
            ),
            "entities": {},
            "retrieval_query": "remote work policy core hours",
            "confidence": 0.9,
            "uncertainties": [],
        }
    if eid == "email-contract-review":
        return {
            "intent": "contract_review",
            "priority": "high",
            "summary": (
                "Legal needs an urgent review of the Acme vendor MSA before Thursday. "
                "The liability cap is missing and the indemnification clause is "
                "unusual; the standard cap figure and escalation contact are unknown."
            ),
            "entities": {
                "people": ["Priya"],
                "project": "Acme vendor MSA",
                "deadline": "Thursday",
            },
            "retrieval_query": (
                "contract review policy; standard liability cap; vendor MSA "
                "escalation contact"
            ),
            "confidence": 0.4,
            "uncertainties": [
                "standard liability cap figure not found in available context",
                "escalation contact for vendor MSA is unknown",
            ],
        }
    if eid == "email-newsletter":
        return {
            "intent": "newsletter",
            "priority": "low",
            "summary": (
                "Weekly dev tools digest: a terminal multiplexer hits 1.0, notes on "
                "type inference in 2026, and one team's move off microservices."
            ),
            "entities": {},
            "retrieval_query": "",
            "confidence": 0.95,
            "uncertainties": [],
        }
    # Unknown email -> conservative: low confidence + explicit uncertainty.
    return {
        "intent": "other",
        "priority": "normal",
        "summary": "Unrecognized email; structured analysis not available.",
        "entities": {},
        "retrieval_query": "",
        "confidence": 0.2,
        "uncertainties": ["email is not in the known fixture set; analysis unavailable"],
    }


class FakeModel:
    """Deterministic model double satisfying the ModelProvider protocol."""

    name = "fake-model-v1"

    def analyze_email(
        self,
        email: Email,
        prompt_version: str,
        *,
        repair_context: RepairContext | None = None,
    ) -> ModelCallResult:
        # repair_context is ignored on purpose: FakeModel always emits a valid
        # proposal. Repair behavior is tested via a broken-provider double.
        return ModelCallResult(
            raw_output=_proposal_for(email),
            usage=_FAKE_USAGE,
            model=self.name,
        )
