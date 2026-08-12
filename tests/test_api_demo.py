"""Module 7 — HTTP demo, query projections, trace, and confirmed memory."""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.domain.enums import ToolName
from app.main import create_app
from app.tools.reliability import FailureInjector, FailureMode


@pytest.fixture
def demo(tmp_path):
    application = create_app(tmp_path / "runtime")
    with TestClient(application, raise_server_exceptions=False) as client:
        yield application, client


def _start_alpha(client: TestClient) -> dict:
    response = client.post("/api/runs", json={"email_id": "email-alpha-review"})
    assert response.status_code == 201, response.text
    return response.json()["run"]


def _decision(run: dict, value: str = "approve") -> dict:
    approval = run["state"]["pending_approval"]
    return {
        "approval_id": approval["approval_id"],
        "payload_hash": approval["payload_hash"],
        "decision": value,
    }


def test_shell_health_and_fixture_inbox_are_available(demo):
    _application, client = demo

    health = client.get("/health")
    shell = client.get("/")
    inbox = client.get("/api/emails")

    assert health.json() == {
        "status": "ok",
        "model": "fake-model-v1",
        "mode": "offline-baseline",
    }
    assert shell.status_code == 200
    assert "ActMail" in shell.text
    assert "Knowledge mailbox" in shell.text
    assert "Mailbox indexed as knowledge" in shell.text
    assert "Human review required before send" in shell.text
    assert "Atlax Tech" in shell.text
    assert "Fiona Lowe" not in shell.text
    assert "DeepSeek not connected" not in shell.text
    assert "/static/app.js" in shell.text
    assert len(inbox.json()["emails"]) == 24
    assert shell.headers["x-frame-options"] == "DENY"
    assert shell.headers["cache-control"] == "no-store"
    assert "default-src 'self'" in shell.headers["content-security-policy"]


def test_demo_ui_exposes_the_control_story_instead_of_only_analysis(demo):
    _application, client = demo

    script = client.get("/static/app.js")
    shell = client.get("/")

    assert script.status_code == 200
    assert script.headers["cache-control"] == "no-store"
    assert "ActMail treats mail as a knowledge base" in script.text
    assert "DeepSeek is writing" in script.text
    assert "Human review required before send" in shell.text
    assert 'id="account-dialog"' in shell.text
    assert 'id="reply-all-toolbar"' in shell.text
    assert 'id="mark-unread-message"' in shell.text
    assert 'id="more-popover"' in shell.text
    assert "/api/mailbox/assistant/plans" in script.text
    assert "/api/mailbox/drafts/" in script.text
    assert "document.elementFromPoint(pointerEvent.clientX" in script.text
    assert 'openAnchoredDialog("labels-dialog", "manage-labels")' in script.text
    assert "attachments_ignored" not in script.text


def test_alpha_run_pauses_with_confirmed_memory_and_zero_high_writes(demo):
    application, client = demo

    run = _start_alpha(client)

    assert run["status"] == "awaiting_approval"
    assert run["state"]["analysis"]["intent"] == "meeting_request"
    memory_hits = [
        hit
        for hit in run["state"]["context_hits"]
        if hit["source_type"] == "user_memory"
    ]
    assert [hit["snippet"] for hit in memory_hits] == [
        "Default meeting duration is 30 minutes.",
        "Working hours are 09:00–17:00 in Asia/Shanghai.",
    ]
    assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 0
    assert application.state.container.tool_store.count(ToolName.CALENDAR_CREATE_EVENT) == 0
    assert application.state.container.tool_store.count(ToolName.MAIL_SAVE_DRAFT) == 1
    plan_actions = run["state"]["plan"]["actions"]
    send = next(
        action
        for action in plan_actions
        if action["tool_args"]["tool"] == "mail.send"
    )
    draft = next(
        action
        for action in plan_actions
        if action["tool_args"]["tool"] == "mail.save_draft"
    )
    assert send["model_risk"] == "low"
    assert send["authoritative_risk"] == "high"
    assert send["approval_required"] is True
    assert draft["authoritative_risk"] == "low"
    assert draft["approval_required"] is False

    nodes = [event["node"] for event in run["events"]]
    assert nodes[:5] == [
        "load_email",
        "analyze_email",
        "retrieve_context",
        "build_plan",
        "guard_plan",
    ]
    assert "permission_gate" in nodes
    assert "await_approval" in nodes
    # Trace details are intentionally redacted: the full mail body appears in
    # approval state, but never in event metadata.
    assert "Hi Dana" not in json.dumps(run["events"])


def test_exact_approve_executes_once_and_duplicate_click_is_idempotent(demo):
    application, client = demo
    paused = _start_alpha(client)
    payload = _decision(paused)

    first = client.post(
        f"/api/runs/{paused['run_id']}/decision",
        json=payload,
    )
    second = client.post(
        f"/api/runs/{paused['run_id']}/decision",
        json=payload,
    )

    assert first.status_code == 200
    assert first.json()["run"]["status"] == "succeeded"
    assert second.status_code == 200
    assert second.json()["run"]["status"] == "succeeded"
    assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 1
    assert application.state.container.tool_store.count(ToolName.CALENDAR_CREATE_EVENT) == 1
    assert application.state.container.tool_store.count(ToolName.MAIL_SAVE_DRAFT) == 1


def test_reject_keeps_all_high_risk_side_effects_at_zero(demo):
    application, client = demo
    paused = _start_alpha(client)

    response = client.post(
        f"/api/runs/{paused['run_id']}/decision",
        json=_decision(paused, "reject"),
    )

    assert response.status_code == 200
    assert response.json()["run"]["status"] == "rejected"
    assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 0
    assert application.state.container.tool_store.count(ToolName.CALENDAR_CREATE_EVENT) == 0


def test_changed_approval_hash_returns_stable_error_without_stack(demo):
    application, client = demo
    paused = _start_alpha(client)
    payload = _decision(paused)
    payload["payload_hash"] = "0" * 64

    response = client.post(
        f"/api/runs/{paused['run_id']}/decision",
        json=payload,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "APPROVAL_CONFLICT"
    assert "traceback" not in response.text.lower()
    assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 0
    stored = client.get(f"/api/runs/{paused['run_id']}").json()["run"]
    assert stored["status"] == "awaiting_approval"


def test_active_run_conflict_points_to_existing_run(demo):
    _application, client = demo
    first = _start_alpha(client)

    duplicate = client.post("/api/runs", json={"email_id": "email-alpha-review"})

    assert duplicate.status_code == 409
    assert duplicate.json()["error"] == {
        "code": "ACTIVE_RUN_EXISTS",
        "message": f"email already has active run {first['run_id']}",
        "retryable": False,
        "run_id": first["run_id"],
    }


def test_confirmed_memory_is_explicit_bounded_and_idempotent(demo):
    _application, client = demo
    content = "Prefer meetings after 10:00 local time."

    first = client.post("/api/memories", json={"content": content})
    second = client.post("/api/memories", json={"content": content})
    memories = client.get("/api/memories").json()["memories"]
    empty = client.post("/api/memories", json={"content": "   "})

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["memory"]["memory_id"] == second.json()["memory"]["memory_id"]
    assert [item["content"] for item in memories].count(content) == 1
    assert empty.status_code == 422
    assert empty.json()["error"]["code"] == "INVALID_VALUE"


def test_reset_clears_runs_effects_and_restores_two_demo_preferences(demo):
    application, client = demo
    paused = _start_alpha(client)
    client.post(
        f"/api/runs/{paused['run_id']}/decision",
        json=_decision(paused),
    )
    assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 1

    reset = client.post("/api/demo/reset")

    assert reset.json() == {"status": "reset", "email_count": 24, "memory_count": 2}
    assert client.get(f"/api/runs/{paused['run_id']}").status_code == 404
    assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 0


def test_api_retry_runs_only_failed_retryable_action(tmp_path):
    injector = FailureInjector()
    injector.add(ToolName.CALENDAR_CREATE_EVENT, FailureMode.TRANSIENT_BEFORE_EFFECT)
    injector.add(ToolName.CALENDAR_CREATE_EVENT, FailureMode.TRANSIENT_BEFORE_EFFECT)
    application = create_app(tmp_path / "retry-runtime", failure_injector=injector)
    with TestClient(application, raise_server_exceptions=False) as client:
        paused = _start_alpha(client)
        partial = client.post(
            f"/api/runs/{paused['run_id']}/decision",
            json=_decision(paused),
        ).json()["run"]
        assert partial["status"] == "partial"
        assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 1
        assert application.state.container.tool_store.count(ToolName.CALENDAR_CREATE_EVENT) == 0

        retried = client.post(f"/api/runs/{paused['run_id']}/retry")

        assert retried.status_code == 200, retried.text
        assert retried.json()["run"]["status"] == "succeeded"
        assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 1
        assert application.state.container.tool_store.count(ToolName.CALENDAR_CREATE_EVENT) == 1


def test_demo_failure_control_exposes_partial_then_manual_recovery(demo):
    application, client = demo
    armed = client.post("/api/demo/fail-next-calendar")
    paused = _start_alpha(client)

    partial = client.post(
        f"/api/runs/{paused['run_id']}/decision",
        json=_decision(paused),
    ).json()["run"]

    assert armed.json() == {
        "status": "armed",
        "tool": "calendar.create_event",
        "automatic_failures": 2,
    }
    assert partial["status"] == "partial"
    failed = next(
        result
        for result in partial["state"]["action_results"]
        if result["tool"] == "calendar.create_event"
    )
    assert failed["status"] == "failed"
    assert failed["retryable"] is True
    assert failed["attempt"] == 2
    assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 1
    assert application.state.container.tool_store.count(ToolName.CALENDAR_CREATE_EVENT) == 0

    recovered = client.post(f"/api/runs/{paused['run_id']}/retry").json()["run"]

    assert recovered["status"] == "succeeded"
    assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 1
    assert application.state.container.tool_store.count(ToolName.CALENDAR_CREATE_EVENT) == 1


def test_reset_disarms_demo_failure(demo):
    _application, client = demo
    client.post("/api/demo/fail-next-calendar")
    client.post("/api/demo/reset")
    paused = _start_alpha(client)

    completed = client.post(
        f"/api/runs/{paused['run_id']}/decision",
        json=_decision(paused),
    ).json()["run"]

    calendar = next(
        result
        for result in completed["state"]["action_results"]
        if result["tool"] == "calendar.create_event"
    )
    assert completed["status"] == "succeeded"
    assert calendar["attempt"] == 1


def test_unknown_resources_and_extra_fields_use_stable_error_shape(demo):
    _application, client = demo

    missing = client.get("/api/emails/not-real")
    invalid = client.post(
        "/api/runs",
        json={"email_id": "email-alpha-review", "unexpected": True},
    )

    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "EMAIL_NOT_FOUND"
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "REQUEST_VALIDATION_ERROR"


def test_unexpected_exception_is_redacted_at_http_boundary(demo, monkeypatch):
    application, client = demo

    def broken_email(_email_id: str):
        raise RuntimeError("secret provider detail at /private/internal/path.py")

    monkeypatch.setattr(application.state.container.service, "get_email", broken_email)

    response = client.get("/api/emails/email-alpha-review")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "An unexpected internal error occurred.",
            "retryable": False,
            "run_id": None,
        }
    }
    assert "secret provider" not in response.text
    assert "private/internal" not in response.text
