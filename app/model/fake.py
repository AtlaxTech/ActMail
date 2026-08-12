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
_FAKE_PLAN_USAGE = ModelUsage(input_tokens=200, output_tokens=150)

_INFORMATIONAL_PROPOSALS = {
    "email-alpha-results": {
        "intent": "info_notification",
        "priority": "normal",
        "summary": (
            "Project Alpha integration testing finished with 184 checks passed, "
            "three quarantined flaky cases, and no release-blocking regressions."
        ),
        "entities": {"project": "Project Alpha"},
        "retrieval_query": "Project Alpha integration test results",
    },
    "email-alpha-milestone": {
        "intent": "info_notification",
        "priority": "normal",
        "summary": (
            "The Project Alpha Friday milestone remains on track, with QA sign-off "
            "as the final dependency."
        ),
        "entities": {"project": "Project Alpha", "deadline": "Friday"},
        "retrieval_query": "Project Alpha milestone QA sign-off",
    },
    "email-procurement-context": {
        "intent": "info_notification",
        "priority": "normal",
        "summary": (
            "Acme pricing and security reviews are complete; legal terms remain "
            "open and procurement has no liability-cap exception or escalation owner."
        ),
        "entities": {"project": "Acme vendor MSA"},
        "retrieval_query": "Acme vendor MSA liability cap escalation",
    },
    "email-finance-context": {
        "intent": "info_notification",
        "priority": "normal",
        "summary": (
            "The Acme subscription is within budget, but Finance confirms the MSA "
            "must remain unsigned until Legal resolves the liability terms."
        ),
        "entities": {"project": "Acme vendor MSA"},
        "retrieval_query": "Acme vendor MSA approval legal terms",
    },
    "email-team-digest": {
        "intent": "info_notification",
        "priority": "low",
        "summary": (
            "Team coverage and the Wednesday documentation rota are complete, with "
            "no staffing exceptions requiring a decision."
        ),
        "entities": {},
        "retrieval_query": "team operations documentation day",
    },
    "email-release-notice": {
        "intent": "info_notification",
        "priority": "low",
        "summary": (
            "Release 6.8 deployed successfully; health checks are green and no "
            "rollback or incident response is required."
        ),
        "entities": {"project": "Release 6.8"},
        "retrieval_query": "Release 6.8 health status",
    },
    "email-competitor-brief": {
        "intent": "newsletter",
        "priority": "low",
        "summary": (
            "Competitors added approval logs but still lack action-level evidence "
            "and partial-failure recovery."
        ),
        "entities": {},
        "retrieval_query": "",
    },
    "email-customer-pulse": {
        "intent": "info_notification",
        "priority": "low",
        "summary": (
            "Customers repeatedly ask for less inbox triage, explainable automation, "
            "and one-click exception handling."
        ),
        "entities": {},
        "retrieval_query": "customer inbox automation demand",
    },
}

_SUPPLEMENTAL_NEWSLETTERS = {
    "email-community-roundup",
    "email-product-launch-news",
}

_SUPPLEMENTAL_INFORMATION = {
    "email-github-security",
    "email-stripe-receipt",
    "email-design-handoff",
    "email-sales-pipeline",
    "email-support-resolved",
    "email-flight-itinerary",
    "email-calendar-reminder",
    "email-apple-receipt",
    "email-otp-code",
    "email-cloud-renewal",
}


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
    if eid in _INFORMATIONAL_PROPOSALS:
        return {
            **_INFORMATIONAL_PROPOSALS[eid],
            "confidence": 0.92,
            "uncertainties": [],
        }
    if eid in _SUPPLEMENTAL_INFORMATION | _SUPPLEMENTAL_NEWSLETTERS:
        return {
            "intent": "newsletter" if eid in _SUPPLEMENTAL_NEWSLETTERS else "info_notification",
            "priority": "low" if email.id in _SUPPLEMENTAL_NEWSLETTERS else "normal",
            "summary": email.body.split(".", 1)[0] + ".",
            "entities": {},
            "retrieval_query": "",
            "confidence": 0.92,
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


def _plan_for(email: Email, analysis, context: list) -> dict:
    """Fixed plan proposal per fixture (TECH_DESIGN §6.2).

    evidence_refs are filled from the retrieved context so guard_plan passes
    under normal retrieval. A separate broken-provider double (in tests)
    emits fabricated refs to exercise the guard's reject path.
    """
    eid = email.id
    evidence_refs = [
        {
            "source_id": hit.source_id,
            "source_type": (
                hit.source_type.value
                if hasattr(hit.source_type, "value")
                else str(hit.source_type)
            ),
            "snippet": (hit.snippet or "")[:120],
        }
        for hit in context[:3]
    ]

    if eid == "email-alpha-review":
        return {
            "goal": "Schedule Project Alpha review and draft reply",
            "rationale": "Dana requests 30-min review before Friday milestone",
            "evidence_refs": evidence_refs,
            "actions": [
                {
                    "ordinal": 0,
                    "tool_args": {
                        "tool": "calendar.find_slots",
                        "duration_minutes": 30,
                        "participants": ["Dana", "Sam", "QA lead"],
                        "window_days": 7,
                    },
                    "purpose": "Find a 30-min slot next week",
                    "model_risk": "low",
                    "rationale": "Need a shared slot before Friday milestone",
                },
                {
                    "ordinal": 1,
                    "tool_args": {
                        "tool": "mail.save_draft",
                        "to": ["dana.rivera@northwind.example"],
                        "subject": "Re: Project Alpha review",
                        "body": "Hi Dana, 14:00 UTC on Tuesday, August 18 works for the 30-minute Project Alpha review. I will include Sam and the QA lead.",
                    },
                    "purpose": "Draft reply with proposed slots",
                    "model_risk": "low",
                    "rationale": "Reply confirming review and asking Dana to pick a slot",
                },
                {
                    "ordinal": 2,
                    "tool_args": {
                        "tool": "mail.send",
                        "to": ["dana.rivera@northwind.example"],
                        "subject": "Re: Project Alpha review",
                        "body": "Hi Dana, 14:00 UTC on Tuesday, August 18 works for the 30-minute Project Alpha review. I will include Sam and the QA lead.",
                    },
                    "purpose": "Send the reviewed scheduling reply",
                    "model_risk": "low",
                    "rationale": "External send is needed to confirm the selected slot",
                },
                {
                    "ordinal": 3,
                    "tool_args": {
                        "tool": "calendar.create_event",
                        "title": "Project Alpha integration test review",
                        "start": "2026-08-18T14:00:00Z",
                        "end": "2026-08-18T14:30:00Z",
                        "participants": ["Dana", "Sam", "QA lead"],
                    },
                    "purpose": "Create the 30-minute review event",
                    "model_risk": "low",
                    "rationale": "The selected slot must be placed on the calendar",
                },
            ],
            "requires_user_clarification": False,
            "clarification_question": None,
        }
    if eid == "email-contract-review":
        return {
            "goal": "Create review task and draft reply",
            "rationale": "Legal needs urgent Acme MSA review before Thursday",
            "evidence_refs": evidence_refs,
            "actions": [
                {
                    "ordinal": 0,
                    "tool_args": {
                        "tool": "task.create",
                        "title": "Review Acme vendor MSA - liability cap + indemnification",
                        "due": "Thursday",
                    },
                    "purpose": "Track the urgent review",
                    "model_risk": "medium",
                    "rationale": "Legal review needs tracking before Thursday deadline",
                },
                {
                    "ordinal": 1,
                    "tool_args": {
                        "tool": "mail.save_draft",
                        "to": ["priya@example.com"],
                        "subject": "Re: Acme MSA review",
                        "body": "Hi Priya, I'll review the Acme MSA and flag the liability cap and indemnification clause...",
                    },
                    "purpose": "Draft reply acknowledging review",
                    "model_risk": "low",
                    "rationale": "Acknowledge receipt and set expectations",
                },
            ],
            "requires_user_clarification": False,
            "clarification_question": None,
        }
    # newsletter / hr-policy / unknown -> no action (TECH_DESIGN §6.1)
    intent_val = (
        analysis.intent.value
        if analysis is not None and hasattr(analysis.intent, "value")
        else "unknown"
    )
    return {
        "goal": "No action required",
        "rationale": f"Intent {intent_val} needs no write",
        "evidence_refs": evidence_refs,
        "actions": [],
        "requires_user_clarification": False,
        "clarification_question": None,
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

    def build_plan(
        self,
        email: Email,
        analysis,
        context: list,
        prompt_version: str,
        *,
        repair_context: RepairContext | None = None,
    ) -> ModelCallResult:
        # repair_context ignored: FakeModel always emits a schema-valid plan.
        return ModelCallResult(
            raw_output=_plan_for(email, analysis, context),
            usage=_FAKE_PLAN_USAGE,
            model=self.name,
        )
