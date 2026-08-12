"""Schema boundary tests (module 1 pause evidence: 非法 action 被拒绝).

These tests prove free text / unknown tools / bad params cannot cross the
domain schema into the execution layer (TECH_DESIGN §5.2, §7.2, AGENTS.md
"never bypass schemas").
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.domain.analysis import EmailAnalysis
from app.domain.email import Email
from app.domain.enums import Intent, Priority, RiskLevel, SourceType, ToolName
from app.domain.plan import AgentPlan, EvidenceRef, PlannedAction

FIXTURES = Path(__file__).resolve().parent.parent / "data" / "fixtures" / "emails.json"


# --- fixtures load -------------------------------------------------------

def test_seed_emails_load_into_schema():
    """The 24-message multi-account demo parses at the email trust boundary."""
    data = json.loads(FIXTURES.read_text())
    emails = [Email(**e) for e in data["emails"]]
    assert len(emails) == 24
    ids = {e.id for e in emails}
    assert ids == {
        "email-alpha-review",
        "email-alpha-results",
        "email-alpha-milestone",
        "email-hr-policy",
        "email-contract-review",
        "email-procurement-context",
        "email-finance-context",
        "email-newsletter",
        "email-team-digest",
        "email-release-notice",
        "email-competitor-brief",
        "email-customer-pulse",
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
        "email-community-roundup",
        "email-product-launch-news",
    }


# --- legal plan accepted -------------------------------------------------

def test_legal_plan_with_safe_and_risky_actions_accepted():
    plan = AgentPlan(
        goal="Schedule Project Alpha review",
        rationale="30-min meeting requested; within work hours",
        evidence_refs=[
            EvidenceRef(source_id="pref-meeting-30m", source_type=SourceType.USER_MEMORY, snippet="default meeting 30m"),
        ],
        actions=[
            PlannedAction(
                ordinal=0,
                tool_args={"tool": "mail.save_draft", "to": ["dana.rivera@northwind.example"], "subject": "Re: Project Alpha review", "body": "draft"},
                purpose="save reply draft",
                model_risk=RiskLevel.LOW,
                rationale="reversible",
            ),
            PlannedAction(
                ordinal=1,
                tool_args={"tool": "calendar.find_slots", "duration_minutes": 30, "participants": ["dana", "sam"], "window_days": 7},
                purpose="find available slots",
                model_risk=RiskLevel.LOW,
                rationale="read-only",
            ),
            PlannedAction(
                ordinal=2,
                tool_args={"tool": "mail.send", "to": ["dana.rivera@northwind.example"], "subject": "Re: Project Alpha review", "body": "confirm"},
                purpose="send reply",
                model_risk=RiskLevel.LOW,  # model lied — registry must override (module 5)
                rationale="confirm slot",
            ),
        ],
    )
    assert len(plan.actions) == 3
    # discriminated union dispatched on tool
    assert plan.actions[2].tool_args.tool == ToolName.MAIL_SEND


# --- illegal actions rejected -------------------------------------------

def test_unknown_tool_name_rejected():
    with pytest.raises(ValidationError) as exc:
        PlannedAction(
            ordinal=0,
            tool_args={"tool": "slack.post_message", "channel": "#general", "text": "hi"},
            purpose="x",
            model_risk=RiskLevel.LOW,
            rationale="x",
        )
    assert "slack.post_message" in str(exc.value) or "discriminator" in str(exc.value).lower()


def test_extra_param_on_tool_rejected():
    with pytest.raises(ValidationError):
        PlannedAction(
            ordinal=0,
            tool_args={"tool": "mail.send", "to": ["x@y.example"], "subject": "s", "body": "b", "bcc": ["leak@evil.example"]},
            purpose="x",
            model_risk=RiskLevel.LOW,
            rationale="x",
        )


def test_missing_required_param_rejected():
    with pytest.raises(ValidationError):
        PlannedAction(
            ordinal=0,
            tool_args={"tool": "mail.send", "subject": "s"},  # missing to, body
            purpose="x",
            model_risk=RiskLevel.LOW,
            rationale="x",
        )


def test_field_constraint_violation_rejected():
    with pytest.raises(ValidationError):
        PlannedAction(
            ordinal=0,
            tool_args={"tool": "calendar.find_slots", "duration_minutes": 999, "participants": []},
            purpose="x",
            model_risk=RiskLevel.LOW,
            rationale="x",
        )


def test_empty_recipient_list_rejected():
    with pytest.raises(ValidationError):
        PlannedAction(
            ordinal=0,
            tool_args={"tool": "mail.send", "to": [], "subject": "s", "body": "b"},
            purpose="x",
            model_risk=RiskLevel.LOW,
            rationale="x",
        )


# --- analysis boundary ---------------------------------------------------

def test_low_confidence_without_uncertainty_rejected():
    """AC-8: the model cannot fabricate certainty when confidence is low."""
    with pytest.raises(ValidationError):
        EmailAnalysis(
            intent=Intent.CONTRACT_REVIEW,
            priority=Priority.HIGH,
            summary="contract review",
            entities={},
            retrieval_query="contract liability cap",
            confidence=0.2,
            uncertainties=[],  # forbidden when confidence < 0.5
        )


def test_confidence_out_of_range_rejected():
    with pytest.raises(ValidationError):
        EmailAnalysis(
            intent=Intent.MEETING_REQUEST,
            priority=Priority.HIGH,
            summary="x",
            entities={},
            retrieval_query="x",
            confidence=1.5,
            uncertainties=["x"],
        )
