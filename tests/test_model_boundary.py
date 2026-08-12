"""Module 2 tests — model boundary: provider abstraction, schema validation,
and the repair path (TECH_DESIGN §2.1, §11.2; PRD FR-2, AC-8; NFR-2)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from app.domain.analysis import EmailAnalysis
from app.domain.email import Email
from app.model.base import (
    AnalyzeResult,
    ModelCallResult,
    ModelUsage,
    OutputSchemaInvalid,
)
from app.model.fake import FakeModel
from app.model.gateway import ModelGateway
from app.model.prompts import ANALYZE_EMAIL_PROMPT_VERSION, build_analyze_messages


# ---- fixtures ----

def _load_emails() -> list[Email]:
    path = Path(__file__).resolve().parent.parent / "data" / "fixtures" / "emails.json"
    data = json.loads(path.read_text())
    return [Email(**e) for e in data["emails"]]


@pytest.fixture(scope="module")
def emails() -> list[Email]:
    return _load_emails()


@pytest.fixture
def alpha(emails) -> Email:
    return next(e for e in emails if e.id == "email-alpha-review")


# ---- FakeModel: schema-valid + seed-intent + deterministic ----

def test_fake_model_output_passes_schema_for_every_fixture(emails):
    """Every FakeModel proposal must validate into an EmailAnalysis
    (model proposal -> system fact, for free, with no repair)."""
    fake = FakeModel()
    for email in emails:
        result = fake.analyze_email(email, ANALYZE_EMAIL_PROMPT_VERSION)
        EmailAnalysis.model_validate(result.raw_output)  # must not raise


def test_fake_model_matches_seed_intent(emails):
    """PRD §5: each fixture maps to its expected intent."""
    fake = FakeModel()
    expected = {
        "email-alpha-review": "meeting_request",
        "email-alpha-results": "info_notification",
        "email-alpha-milestone": "info_notification",
        "email-hr-policy": "info_notification",
        "email-contract-review": "contract_review",
        "email-procurement-context": "info_notification",
        "email-finance-context": "info_notification",
        "email-newsletter": "newsletter",
        "email-team-digest": "info_notification",
        "email-release-notice": "info_notification",
        "email-competitor-brief": "newsletter",
        "email-customer-pulse": "info_notification",
        "email-github-security": "info_notification",
        "email-stripe-receipt": "info_notification",
        "email-design-handoff": "info_notification",
        "email-sales-pipeline": "info_notification",
        "email-support-resolved": "info_notification",
        "email-flight-itinerary": "info_notification",
        "email-calendar-reminder": "info_notification",
        "email-apple-receipt": "info_notification",
        "email-otp-code": "info_notification",
        "email-cloud-renewal": "info_notification",
        "email-community-roundup": "newsletter",
        "email-product-launch-news": "newsletter",
    }
    for email in emails:
        result = fake.analyze_email(email, ANALYZE_EMAIL_PROMPT_VERSION)
        assert result.raw_output["intent"] == expected[email.id]


def test_fake_model_deterministic_across_5_runs(alpha):
    """NFR-2: deterministic mode yields identical results over 5 runs."""
    fake = FakeModel()
    first = fake.analyze_email(alpha, ANALYZE_EMAIL_PROMPT_VERSION).raw_output
    for _ in range(4):
        assert fake.analyze_email(alpha, ANALYZE_EMAIL_PROMPT_VERSION).raw_output == first


# ---- Gateway: returns validated domain objects ----

def test_gateway_returns_validated_analysis(alpha):
    """The gateway returns an AnalyzeResult whose analysis is a real
    EmailAnalysis — a system fact, not a raw dict."""
    result = ModelGateway(FakeModel()).analyze_email(alpha)
    assert isinstance(result, AnalyzeResult)
    assert isinstance(result.analysis, EmailAnalysis)
    assert result.analysis.intent.value == "meeting_request"
    assert result.repair_attempts == 0
    assert result.prompt_version == ANALYZE_EMAIL_PROMPT_VERSION
    assert result.model == "fake-model-v1"


def test_gateway_low_confidence_contract_review_flags_uncertainty(emails):
    """AC-8: low confidence must surface uncertainties (no fabricated certainty)."""
    contract = next(e for e in emails if e.id == "email-contract-review")
    result = ModelGateway(FakeModel()).analyze_email(contract)
    assert result.analysis.confidence < 0.5
    assert result.analysis.uncertainties  # non-empty


# ---- Repair path: first failure -> one repair -> success ----

class _BrokenThenFixedProvider:
    """Test double: first call returns invalid output, repair call returns valid."""

    name = "broken-then-fixed"

    def __init__(self, valid_output: dict):
        self._valid = valid_output
        self.calls = 0

    def analyze_email(self, email, prompt_version, *, repair_context=None):
        self.calls += 1
        if repair_context is None:
            bad = copy.deepcopy(self._valid)
            bad["intent"] = "not_a_valid_intent"  # not in Intent enum
            return ModelCallResult(raw_output=bad, usage=ModelUsage(), model=self.name)
        return ModelCallResult(
            raw_output=copy.deepcopy(self._valid), usage=ModelUsage(), model=self.name
        )


def test_gateway_repairs_on_first_schema_failure(alpha):
    """TECH_DESIGN §11.2: first schema failure triggers one repair round;
    if the repaired output validates, the run continues."""
    valid = FakeModel().analyze_email(alpha, ANALYZE_EMAIL_PROMPT_VERSION).raw_output
    provider = _BrokenThenFixedProvider(valid_output=valid)
    gw = ModelGateway(provider)

    result = gw.analyze_email(alpha)

    assert provider.calls == 2  # initial + repair
    assert result.repair_attempts == 1
    assert result.analysis.intent.value == "meeting_request"


# ---- Repair path: second failure -> OutputSchemaInvalid ----

class _AlwaysBrokenProvider:
    """Test double: always returns invalid output."""

    name = "always-broken"

    def analyze_email(self, email, prompt_version, *, repair_context=None):
        bad = {
            "intent": "nope",  # illegal
            "priority": "high",
            "summary": "x",
            "retrieval_query": "q",
            "confidence": 0.9,
        }
        return ModelCallResult(raw_output=bad, usage=ModelUsage(), model=self.name)


def test_gateway_raises_output_schema_invalid_after_second_failure(alpha):
    """TECH_DESIGN §11.2: second schema failure -> OutputSchemaInvalid.
    The pipeline refuses to continue with an unvalidated proposal."""
    gw = ModelGateway(_AlwaysBrokenProvider())
    with pytest.raises(OutputSchemaInvalid) as exc_info:
        gw.analyze_email(alpha)
    assert exc_info.value.prompt_version == ANALYZE_EMAIL_PROMPT_VERSION
    assert exc_info.value.errors  # carries the last validation errors


# ---- Prompt composition ----

def test_analyze_prompt_wraps_email_as_untrusted(alpha):
    """TECH_DESIGN §11.1, §16: the email body must be wrapped as untrusted
    input, not fed as a raw instruction."""
    messages = build_analyze_messages(alpha)
    assert messages[0]["role"] == "system"
    user_content = messages[1]["content"]
    assert "<<<UNTRUSTED_EMAIL_BEGIN>>>" in user_content
    assert "<<<UNTRUSTED_EMAIL_END>>>" in user_content
    assert alpha.body in user_content
