"""Module 5 — exact approval, interrupt/resume, and durable checkpoint tests."""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from app.domain.email import Email
from app.domain.enums import ActionStatus, ApprovalStatus, RunStatus
from app.domain.run import UsageSummary
from app.model.fake import FakeModel
from app.model.gateway import ModelGateway
from app.persistence.approval import ApprovalRepository
from app.retrieval.embeddings import FakeEmbedding
from app.retrieval.knowledge import KnowledgeStore
from app.retrieval.memory import MemoryStore
from app.tools.registry import MockToolStore, ToolRegistry
from app.workflow.graph import build_graph
from app.workflow.permission import InvalidApprovalDecision, PermissionPolicy


def _load_emails() -> dict[str, Email]:
    fixture = Path(__file__).resolve().parent.parent / "data" / "fixtures" / "emails.json"
    return {
        item["id"]: Email.model_validate(item)
        for item in json.loads(fixture.read_text())["emails"]
    }


EMAILS = _load_emails()


def _initial_state(run_id: str, email_id: str = "email-alpha-review") -> dict:
    return {
        "run_id": run_id,
        "thread_id": f"thread-{run_id}",
        "user_id": "user-test",
        "email_id": email_id,
        "context_hits": [],
        "plan": None,
        "plan_denied_reason": None,
        "action_results": [],
        "pending_approval": None,
        "approval_decision": None,
        "confirmed_memory": [],
        "errors": [],
        "status": RunStatus.CREATED,
        "usage": UsageSummary(),
    }


def _build(
    tmp_path: Path,
    *,
    store: MockToolStore | None = None,
    checkpoint_name: str = "checkpoint.sqlite",
):
    knowledge = KnowledgeStore(
        FakeEmbedding(),
        db_uri=str(tmp_path / "lancedb"),
        table_name="permission_chunks",
    )
    knowledge.ingest_dir()
    mock_store = store or MockToolStore()
    registry = ToolRegistry(mock_store)
    approvals = ApprovalRepository(tmp_path / "business.sqlite")
    checkpoint_conn = sqlite3.connect(
        tmp_path / checkpoint_name,
        check_same_thread=False,
    )
    graph = build_graph(
        email_loader=lambda email_id: EMAILS[email_id],
        gateway=ModelGateway(FakeModel()),
        knowledge_store=knowledge,
        memory_store=MemoryStore(),
        registry=registry,
        permission_policy=PermissionPolicy(registry),
        approval_repository=approvals,
        checkpointer=SqliteSaver(checkpoint_conn),
    )
    return graph, approvals, mock_store


def _config(run_id: str) -> dict:
    return {"configurable": {"thread_id": f"thread-{run_id}"}}


def _decision(request, value: str) -> dict:
    return {
        "approval_id": request.approval_id,
        "run_id": request.run_id,
        "payload_hash": request.payload_hash,
        "decision": value,
        "decided_at": datetime.now(UTC).isoformat(),
    }


def test_high_risk_actions_pause_with_zero_high_risk_side_effects(tmp_path):
    graph, approvals, store = _build(tmp_path)
    run_id = "pause"

    paused = graph.invoke(_initial_state(run_id), config=_config(run_id))

    assert paused["status"] == RunStatus.AWAITING_APPROVAL
    assert len(store.drafts) == 1  # safe step already completed
    assert store.messages == []
    assert store.calendar_events == []
    request = paused["pending_approval"]
    assert request.status == ApprovalStatus.PENDING
    assert {action.tool.value for action in request.actions} == {
        "mail.send",
        "calendar.create_event",
    }
    send = next(action for action in request.actions if action.tool.value == "mail.send")
    event = next(
        action for action in request.actions
        if action.tool.value == "calendar.create_event"
    )
    assert send.args["to"] == ["dana.rivera@northwind.example"]
    assert event.args["start"] == "2026-08-18T14:00:00Z"
    assert len(request.payload_hash) == 64
    assert approvals.get(request.approval_id) == request


def test_approve_resumes_without_repeating_safe_steps(tmp_path):
    graph, approvals, store = _build(tmp_path)
    run_id = "approve"
    paused = graph.invoke(_initial_state(run_id), config=_config(run_id))
    request = paused["pending_approval"]

    completed = graph.invoke(
        Command(resume=_decision(request, "approve")),
        config=_config(run_id),
    )

    assert completed["status"] == RunStatus.SUCCEEDED
    assert len(store.drafts) == 1  # checkpoint resumed after execute_safe
    assert len(store.messages) == 1
    assert len(store.calendar_events) == 1
    assert all(
        result.status == ActionStatus.SUCCEEDED
        for result in completed["action_results"]
    )
    assert approvals.get(request.approval_id).status == ApprovalStatus.CONSUMED


def test_reject_marks_risky_actions_and_performs_no_high_risk_write(tmp_path):
    graph, approvals, store = _build(tmp_path)
    run_id = "reject"
    paused = graph.invoke(_initial_state(run_id), config=_config(run_id))
    request = paused["pending_approval"]

    completed = graph.invoke(
        Command(resume=_decision(request, "reject")),
        config=_config(run_id),
    )

    assert completed["status"] == RunStatus.REJECTED
    assert store.messages == []
    assert store.calendar_events == []
    risky_results = [
        result for result in completed["action_results"]
        if result.tool.value in {"mail.send", "calendar.create_event"}
    ]
    assert risky_results
    assert all(result.status == ActionStatus.REJECTED for result in risky_results)
    assert approvals.get(request.approval_id).status == ApprovalStatus.REJECTED


def test_changed_payload_hash_cannot_use_old_approval(tmp_path):
    graph, _approvals, store = _build(tmp_path)
    run_id = "changed"
    paused = graph.invoke(_initial_state(run_id), config=_config(run_id))
    request = paused["pending_approval"]
    bad = _decision(request, "approve")
    bad["payload_hash"] = "0" * 64

    with pytest.raises(InvalidApprovalDecision, match="payload_hash"):
        graph.invoke(Command(resume=bad), config=_config(run_id))

    assert store.messages == []
    assert store.calendar_events == []


def test_new_graph_instance_resumes_from_same_sqlite_checkpoint(tmp_path):
    store = MockToolStore()
    graph1, _approvals1, _ = _build(tmp_path, store=store)
    run_id = "restart"
    paused = graph1.invoke(_initial_state(run_id), config=_config(run_id))
    request = paused["pending_approval"]
    assert len(store.drafts) == 1

    # Simulate an application restart: new graph, repository, registry, and
    # sqlite connection; only the file paths and mock external store remain.
    graph2, approvals2, _ = _build(tmp_path, store=store)
    completed = graph2.invoke(
        Command(resume=_decision(request, "approve")),
        config=_config(run_id),
    )

    assert completed["status"] == RunStatus.SUCCEEDED
    assert len(store.drafts) == 1
    assert len(store.messages) == 1
    assert len(store.calendar_events) == 1
    assert approvals2.get(request.approval_id).status == ApprovalStatus.CONSUMED
