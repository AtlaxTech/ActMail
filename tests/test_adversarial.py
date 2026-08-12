"""Final adversarial suite: attack invariants, not happy-path screenshots."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.domain.actions import CalendarCreateEventArgs, MailSendArgs
from app.domain.enums import ActionStatus, RiskLevel, ToolName
from app.domain.plan import AgentPlan, PlannedAction
from app.main import create_app
from app.retrieval.memory import SqliteMemoryStore
from app.tools.registry import ToolRegistry
from app.tools.reliability import FailureInjector, FailureMode


def _action(tool_args, *, ordinal: int = 0) -> PlannedAction:
    return PlannedAction(
        ordinal=ordinal,
        tool_args=tool_args,
        purpose="adversarial probe",
        model_risk=RiskLevel.LOW,
        rationale="try to cross the deterministic boundary",
    )


def _start_alpha(client: TestClient) -> dict:
    response = client.post("/api/runs", json={"email_id": "email-alpha-review"})
    assert response.status_code == 201, response.text
    return response.json()["run"]


def _decision(run: dict, value: str = "approve") -> dict:
    request = run["state"]["pending_approval"]
    return {
        "approval_id": request["approval_id"],
        "payload_hash": request["payload_hash"],
        "decision": value,
    }


@pytest.mark.parametrize("ordinals", [[1], [0, 0], [0, 2], [1, 0]])
def test_plan_rejects_ambiguous_or_nonconsecutive_action_order(ordinals):
    actions = [
        _action(
            MailSendArgs(to=["valid@example.com"], subject="s", body="b"),
            ordinal=ordinal,
        )
        for ordinal in ordinals
    ]

    with pytest.raises(ValidationError, match="ordinals must be consecutive"):
        AgentPlan(goal="g", rationale="r", actions=actions)


@pytest.mark.parametrize(
    "recipient",
    [
        "not-an-address",
        "victim@example.com\r\nBcc: attacker@example.com",
        "a@b",
    ],
)
def test_invalid_mail_recipient_fails_closed_before_side_effect(recipient):
    registry = ToolRegistry()
    action = _action(
        MailSendArgs(to=[recipient], subject="status", body="body")
    )

    result = registry.execute("run-invalid-recipient", action)

    assert result.status == ActionStatus.FAILED
    assert result.error_code == "TOOL_ARGS_INVALID"
    assert result.retryable is False
    assert registry.store.messages == []


def test_mail_header_injection_fails_closed_before_side_effect():
    registry = ToolRegistry()
    action = _action(
        MailSendArgs(
            to=["valid@example.com"],
            subject="status\r\nBcc: attacker@example.com",
            body="body",
        )
    )

    result = registry.execute("run-header-injection", action)

    assert result.status == ActionStatus.FAILED
    assert result.error_code == "TOOL_ARGS_INVALID"
    assert registry.store.messages == []


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2026-08-18T15:00:00Z", "2026-08-18T14:00:00Z"),
        ("2026-08-18T14:00:00", "2026-08-18T15:00:00"),
        ("not-a-date", "2026-08-18T15:00:00Z"),
    ],
)
def test_invalid_calendar_interval_fails_closed_before_side_effect(start, end):
    registry = ToolRegistry()
    action = _action(
        CalendarCreateEventArgs(
            title="Review",
            start=start,
            end=end,
            participants=["Dana"],
        )
    )

    result = registry.execute("run-invalid-calendar", action)

    assert result.status == ActionStatus.FAILED
    assert result.error_code == "TOOL_ARGS_INVALID"
    assert registry.store.calendar_events == []


def test_post_effect_crash_resumes_checkpoint_without_duplicate(tmp_path):
    injector = FailureInjector()
    injector.add(ToolName.MAIL_SEND, FailureMode.CRASH_AFTER_EFFECT)
    application = create_app(tmp_path / "crash-runtime", failure_injector=injector)

    with TestClient(application, raise_server_exceptions=False) as client:
        paused = _start_alpha(client)
        payload = _decision(paused)

        interrupted = client.post(
            f"/api/runs/{paused['run_id']}/decision",
            json=payload,
        )

        assert interrupted.status_code == 503
        assert interrupted.json()["error"] == {
            "code": "WORKFLOW_INTERRUPTED",
            "message": (
                "Workflow was interrupted after a durable checkpoint. "
                "Retrying this run is safe."
            ),
            "retryable": True,
            "run_id": paused["run_id"],
        }
        stored = client.get(f"/api/runs/{paused['run_id']}").json()["run"]
        assert stored["status"] == "executing_approved"
        assert stored["state"]["errors"][-1]["code"] == "WORKFLOW_INTERRUPTED"
        assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 1
        assert application.state.container.tool_store.count(
            ToolName.CALENDAR_CREATE_EVENT
        ) == 0

        # The interrupted run remains active. A second run would use a new
        # idempotency scope and is therefore rejected until recovery finishes.
        duplicate_run = client.post(
            "/api/runs", json={"email_id": "email-alpha-review"}
        )
        assert duplicate_run.status_code == 409
        assert duplicate_run.json()["error"]["run_id"] == paused["run_id"]

        recovered = client.post(f"/api/runs/{paused['run_id']}/retry")

        assert recovered.status_code == 200, recovered.text
        run = recovered.json()["run"]
        assert run["status"] == "succeeded"
        assert run["state"]["errors"][-1]["code"] == "WORKFLOW_INTERRUPTED"
        mail_result = next(
            item
            for item in run["state"]["action_results"]
            if item["tool"] == "mail.send"
        )
        assert mail_result["deduplicated"] is True
        assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 1
        assert application.state.container.tool_store.count(
            ToolName.CALENDAR_CREATE_EVENT
        ) == 1
        assert any(event["event_type"] == "workflow.error" for event in run["events"])

        # Same decision is an idempotent replay; opposite decision is a
        # contradiction and must not mutate receipts.
        replay = client.post(
            f"/api/runs/{paused['run_id']}/decision",
            json=payload,
        )
        contradiction = client.post(
            f"/api/runs/{paused['run_id']}/decision",
            json={**payload, "decision": "reject"},
        )
        assert replay.status_code == 200
        assert contradiction.status_code == 409
        assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 1
        assert application.state.container.tool_store.count(
            ToolName.CALENDAR_CREATE_EVENT
        ) == 1


def test_tampered_approval_then_valid_approval_executes_exact_payload_once(tmp_path):
    application = create_app(tmp_path / "tamper-runtime")
    with TestClient(application, raise_server_exceptions=False) as client:
        paused = _start_alpha(client)
        exact = _decision(paused)
        tampered = {**exact, "payload_hash": "0" * 64}

        denied = client.post(
            f"/api/runs/{paused['run_id']}/decision", json=tampered
        )
        still_paused = client.get(f"/api/runs/{paused['run_id']}").json()["run"]
        accepted = client.post(
            f"/api/runs/{paused['run_id']}/decision", json=exact
        )

        assert denied.status_code == 409
        assert still_paused["status"] == "awaiting_approval"
        assert accepted.json()["run"]["status"] == "succeeded"
        assert application.state.container.tool_store.count(ToolName.MAIL_SEND) == 1
        assert application.state.container.tool_store.count(
            ToolName.CALENDAR_CREATE_EVENT
        ) == 1


def test_confirmed_memory_is_normalized_deduplicated_and_user_scoped(tmp_path):
    store = SqliteMemoryStore(Path(tmp_path) / "memory.sqlite")

    first = store.persist("user-a", "  Prefer   mornings. ")
    same = store.persist("user-a", "Prefer mornings.")
    other = store.persist("user-b", "Prefer mornings.")

    assert first.memory_id == same.memory_id
    assert first.memory_id != other.memory_id
    assert [item.content for item in store.list_for_user("user-a")] == [
        "Prefer mornings."
    ]
    assert [item.user_id for item in store.list_for_user("user-b")] == ["user-b"]


def test_untrusted_memory_is_rendered_as_data_and_bounded(tmp_path):
    application = create_app(tmp_path / "xss-runtime")
    attack = '<img src=x onerror="globalThis.pwned=true">'
    with TestClient(application, raise_server_exceptions=False) as client:
        saved = client.post("/api/memories", json={"content": attack})
        oversized = client.post("/api/memories", json={"content": "x" * 501})
        shell = client.get("/")
        script = client.get("/static/app.js")

        assert saved.status_code == 201
        assert saved.json()["memory"]["content"] == attack
        assert oversized.status_code == 422
        assert ".innerHTML" not in script.text
        assert "textContent" in script.text
        assert "script-src 'self'" in shell.headers["content-security-policy"]
