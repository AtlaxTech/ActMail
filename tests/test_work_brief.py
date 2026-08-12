"""AI-native Work Brief projection and idempotent preparation tests."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.domain.enums import ToolName
from app.main import create_app
from app.tools.reliability import FailureInjector, FailureMode


@pytest.fixture
def demo(tmp_path):
    application = create_app(tmp_path / "brief-runtime")
    with TestClient(application, raise_server_exceptions=False) as client:
        yield application, client


def _packet(brief: dict, email_id: str) -> dict:
    return next(
        packet for packet in brief["packets"] if packet["email"]["id"] == email_id
    )


def _decision(packet: dict, value: str = "approve") -> dict:
    approval = packet["approval"]
    return {
        "approval_id": approval["approval_id"],
        "payload_hash": approval["payload_hash"],
        "decision": value,
    }


def test_empty_brief_has_twenty_four_packets_compiled_into_four_missions(demo):
    _application, client = demo

    response = client.get("/api/work-brief")

    assert response.status_code == 200
    brief = response.json()["brief"]
    assert brief["metrics"] == {
        "email_count": 24,
        "mission_count": 4,
        "attention_count": 0,
        "decision_count": 0,
        "no_touch_count": 0,
        "automation_rate": 0,
        "estimated_review_minutes": 8,
        "reclaimed_minutes": 472,
        "evidence_protected_count": 0,
        "safe_steps_completed": 0,
        "writes_waiting": 0,
        "writes_blocked": 0,
        "writes_executed_early": 0,
        "receipt_count": 0,
    }
    assert {packet["category"] for packet in brief["packets"]} == {"preparing"}
    assert all(packet["run_id"] is None for packet in brief["packets"])
    assert [mission["email_count"] for mission in brief["missions"]] == [3, 3, 3, 3]


def test_prepare_creates_decision_ready_batch_from_real_runs(demo):
    application, client = demo

    response = client.post("/api/work-brief/prepare")

    assert response.status_code == 200, response.text
    brief = response.json()["brief"]
    categories = {
        packet["email"]["id"]: packet["category"] for packet in brief["packets"]
    }
    core_categories = {
        "email-contract-review": "blocked_by_evidence",
        "email-alpha-review": "ready_for_approval",
        "email-alpha-results": "fyi_only",
        "email-alpha-milestone": "fyi_only",
        "email-hr-policy": "fyi_only",
        "email-procurement-context": "fyi_only",
        "email-finance-context": "fyi_only",
        "email-newsletter": "fyi_only",
        "email-team-digest": "fyi_only",
        "email-release-notice": "fyi_only",
        "email-competitor-brief": "fyi_only",
        "email-customer-pulse": "fyi_only",
    }
    assert {key: categories[key] for key in core_categories} == core_categories
    assert len(categories) == 24
    assert all(
        category == "fyi_only"
        for email_id, category in categories.items()
        if email_id not in {"email-contract-review", "email-alpha-review"}
    )
    assert brief["metrics"] == {
        "email_count": 24,
        "mission_count": 4,
        "attention_count": 2,
        "decision_count": 1,
        "no_touch_count": 22,
        "automation_rate": 92,
        "estimated_review_minutes": 30,
        "reclaimed_minutes": 450,
        "evidence_protected_count": 1,
        "safe_steps_completed": 4,
        "writes_waiting": 2,
        "writes_blocked": 0,
        "writes_executed_early": 0,
        "receipt_count": 4,
    }
    assert [mission["category"] for mission in brief["missions"]] == [
        "ready_for_approval",
        "blocked_by_evidence",
        "fyi_only",
        "fyi_only",
    ]
    assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 0
    assert (
        application.state.container.tool_store.count(ToolName.CALENDAR_CREATE_EVENT)
        == 0
    )


def test_repeated_prepare_reuses_runs_and_safe_effects(demo):
    application, client = demo
    first = client.post("/api/work-brief/prepare").json()["brief"]

    second = client.post("/api/work-brief/prepare")

    assert second.status_code == 200
    second_brief = second.json()["brief"]
    assert [packet["run_id"] for packet in second_brief["packets"]] == [
        packet["run_id"] for packet in first["packets"]
    ]
    assert application.state.container.tool_store.count(ToolName.MAIL_SAVE_DRAFT) == 2
    assert application.state.container.tool_store.count(ToolName.TASK_CREATE) == 1
    assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 0


def test_evidence_lens_only_contains_retrieved_allowlist_sources(demo):
    _application, client = demo
    brief = client.post("/api/work-brief/prepare").json()["brief"]
    alpha = _packet(brief, "email-alpha-review")

    selected = [item for item in alpha["evidence"] if item["selected_by_plan"]]
    context_ids = {item["source_id"] for item in alpha["evidence"]}
    plan_ids = {
        item["source_id"]
        for item in alpha["evidence"]
        if item["selected_by_plan"]
    }

    assert selected
    assert plan_ids <= context_ids
    assert all(item["supports"] for item in selected)
    assert all(
        support["tool"] in {
            "calendar.find_slots",
            "mail.save_draft",
            "mail.send",
            "calendar.create_event",
        }
        for item in selected
        for support in item["supports"]
    )


def test_run_map_projects_real_interrupt_and_pending_successors(demo):
    _application, client = demo
    brief = client.post("/api/work-brief/prepare").json()["brief"]
    alpha = _packet(brief, "email-alpha-review")
    stages = {stage["key"]: stage for stage in alpha["run_map"]}

    assert stages["understand"]["status"] == "completed"
    assert stages["retrieve"]["nodes"] == ["retrieve_context"]
    assert stages["prepare"]["status"] == "completed"
    assert stages["approval"]["status"] == "waiting"
    assert stages["approval"]["checkpoint"] is True
    assert stages["execute"]["status"] == "pending"
    assert stages["verify"]["status"] == "pending"


def test_approval_moves_same_packet_to_completed_with_receipts(demo):
    _application, client = demo
    prepared = client.post("/api/work-brief/prepare").json()["brief"]
    alpha = _packet(prepared, "email-alpha-review")

    decision = client.post(
        f"/api/runs/{alpha['run_id']}/decision",
        json=_decision(alpha),
    )
    refreshed = client.get("/api/work-brief").json()["brief"]
    completed = _packet(refreshed, "email-alpha-review")

    assert decision.status_code == 200
    assert completed["run_id"] == alpha["run_id"]
    assert completed["category"] == "completed"
    assert refreshed["metrics"]["writes_waiting"] == 0
    assert refreshed["metrics"]["writes_executed_early"] == 0
    assert refreshed["metrics"]["receipt_count"] == 6
    stages = {stage["key"]: stage for stage in completed["run_map"]}
    assert stages["approval"]["status"] == "completed"
    assert stages["execute"]["status"] == "completed"
    assert stages["verify"]["status"] == "completed"


def test_partial_packet_recovers_only_failed_action(tmp_path):
    injector = FailureInjector()
    injector.add(ToolName.CALENDAR_CREATE_EVENT, FailureMode.TRANSIENT_BEFORE_EFFECT)
    injector.add(ToolName.CALENDAR_CREATE_EVENT, FailureMode.TRANSIENT_BEFORE_EFFECT)
    application = create_app(tmp_path / "brief-recovery", failure_injector=injector)
    with TestClient(application, raise_server_exceptions=False) as client:
        prepared = client.post("/api/work-brief/prepare").json()["brief"]
        alpha = _packet(prepared, "email-alpha-review")
        client.post(
            f"/api/runs/{alpha['run_id']}/decision",
            json=_decision(alpha),
        )

        partial_brief = client.get("/api/work-brief").json()["brief"]
        partial = _packet(partial_brief, "email-alpha-review")
        assert partial["category"] == "needs_recovery"
        assert partial["primary_action"] == "recover"

        retry = client.post(f"/api/runs/{alpha['run_id']}/retry")
        recovered = _packet(
            client.get("/api/work-brief").json()["brief"],
            "email-alpha-review",
        )

        assert retry.status_code == 200
        assert recovered["category"] == "completed"
        attempts = {action["tool"]: action["attempt"] for action in recovered["actions"]}
        assert attempts["mail.send"] == 1
        assert attempts["calendar.create_event"] == 3
        assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 1
        assert (
            application.state.container.tool_store.count(ToolName.CALENDAR_CREATE_EVENT)
            == 1
        )
