"""Module 6 — retries, idempotency, crash-window recovery, partial status."""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from app.domain.email import Email
from app.domain.enums import ActionStatus, ApprovalStatus, RunStatus, ToolName
from app.domain.run import UsageSummary
from app.model.fake import FakeModel
from app.model.gateway import ModelGateway
from app.persistence.approval import ApprovalRepository
from app.persistence.execution import SqliteExecutionJournal, SqliteMockToolStore
from app.retrieval.embeddings import FakeEmbedding
from app.retrieval.knowledge import KnowledgeStore
from app.retrieval.memory import MemoryStore
from app.tools.registry import ToolRegistry, idempotency_key_for
from app.tools.reliability import (
    ExecutionStatus,
    FailureInjector,
    FailureMode,
    SimulatedCrashAfterSideEffect,
)
from app.workflow.graph import build_graph
from app.workflow.permission import PermissionPolicy
from app.workflow.retry import retry_failed_actions


def _emails() -> dict[str, Email]:
    path = Path(__file__).resolve().parent.parent / "data" / "fixtures" / "emails.json"
    return {
        item["id"]: Email.model_validate(item)
        for item in json.loads(path.read_text())["emails"]
    }


EMAILS = _emails()


def _alpha_action(tool: ToolName):
    gateway = ModelGateway(FakeModel())
    email = EMAILS["email-alpha-review"]
    analysis = gateway.analyze_email(email).analysis
    plan = gateway.build_plan(email, analysis, []).plan
    return next(action for action in plan.actions if action.tool_args.tool == tool.value)


def _durable_registry(tmp_path: Path, injector: FailureInjector | None = None):
    db_path = tmp_path / "tools.sqlite"
    journal = SqliteExecutionJournal(db_path)
    external = SqliteMockToolStore(db_path)
    registry = ToolRegistry(
        external,
        journal=journal,
        failure_injector=injector,
        max_attempts=2,
    )
    return registry, journal, external


def test_duplicate_execution_returns_same_receipt_and_one_side_effect(tmp_path):
    registry, journal, external = _durable_registry(tmp_path)
    action = _alpha_action(ToolName.MAIL_SEND)

    first = registry.execute("run-dedup", action)
    second = registry.execute("run-dedup", action)

    assert first.status == ActionStatus.SUCCEEDED
    assert second.status == ActionStatus.SUCCEEDED
    assert first.receipt == second.receipt
    assert first.idempotency_key == second.idempotency_key
    assert second.deduplicated is True
    assert external.count(ToolName.MAIL_SEND) == 1
    assert journal.get(first.idempotency_key).attempt == 1


def test_crash_after_external_commit_recovers_by_query_without_duplicate(tmp_path):
    injector = FailureInjector()
    injector.add(ToolName.MAIL_SEND, FailureMode.CRASH_AFTER_EFFECT)
    registry1, journal1, external1 = _durable_registry(tmp_path, injector)
    action = _alpha_action(ToolName.MAIL_SEND)

    with pytest.raises(SimulatedCrashAfterSideEffect):
        registry1.execute("run-crash", action)

    assert external1.count(ToolName.MAIL_SEND) == 1
    key = idempotency_key_for("run-crash", action)
    interrupted = journal1.get(key)
    assert interrupted is not None
    assert interrupted.status == ExecutionStatus.RUNNING
    assert interrupted.receipt is None

    # New process objects, same SQLite file.  The journal says RUNNING while
    # the mock external system already has a receipt.  execute() queries by
    # idempotency key, repairs the journal, and does not write again.
    registry2, journal2, external2 = _durable_registry(tmp_path)
    recovered = registry2.execute("run-crash", action)

    assert recovered.status == ActionStatus.SUCCEEDED
    assert recovered.deduplicated is True
    assert external2.count(ToolName.MAIL_SEND) == 1
    stored = journal2.get(recovered.idempotency_key)
    assert stored.status == ExecutionStatus.SUCCEEDED
    assert stored.attempt == 1


def _initial_state(run_id: str) -> dict:
    return {
        "run_id": run_id,
        "thread_id": f"thread-{run_id}",
        "user_id": "user-test",
        "email_id": "email-alpha-review",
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


def _decision(request, value: str = "approve") -> dict:
    return {
        "approval_id": request.approval_id,
        "run_id": request.run_id,
        "payload_hash": request.payload_hash,
        "decision": value,
        "decided_at": datetime.now(UTC).isoformat(),
    }


def _reliable_graph(tmp_path: Path, injector: FailureInjector):
    registry, journal, external = _durable_registry(tmp_path, injector)
    knowledge = KnowledgeStore(
        FakeEmbedding(),
        db_uri=str(tmp_path / "lancedb"),
        table_name="reliability_chunks",
    )
    knowledge.ingest_dir()
    approvals = ApprovalRepository(tmp_path / "business.sqlite")
    checkpoint = SqliteSaver(
        sqlite3.connect(tmp_path / "checkpoint.sqlite", check_same_thread=False)
    )
    graph = build_graph(
        email_loader=lambda email_id: EMAILS[email_id],
        gateway=ModelGateway(FakeModel()),
        knowledge_store=knowledge,
        memory_store=MemoryStore(),
        registry=registry,
        permission_policy=PermissionPolicy(registry),
        approval_repository=approvals,
        checkpointer=checkpoint,
    )
    return graph, approvals, journal, external


def test_transient_calendar_failure_retries_once_then_succeeds(tmp_path):
    injector = FailureInjector()
    injector.add(
        ToolName.CALENDAR_CREATE_EVENT,
        FailureMode.TRANSIENT_BEFORE_EFFECT,
    )
    graph, approvals, _journal, external = _reliable_graph(tmp_path, injector)
    run_id = "transient"
    config = {"configurable": {"thread_id": f"thread-{run_id}"}}
    paused = graph.invoke(_initial_state(run_id), config=config)

    completed = graph.invoke(
        Command(resume=_decision(paused["pending_approval"])),
        config=config,
    )

    assert completed["status"] == RunStatus.SUCCEEDED
    calendar_result = next(
        result for result in completed["action_results"]
        if result.tool == ToolName.CALENDAR_CREATE_EVENT
    )
    assert calendar_result.status == ActionStatus.SUCCEEDED
    assert calendar_result.attempt == 2
    assert external.count(ToolName.CALENDAR_CREATE_EVENT) == 1
    assert approvals.get(paused["pending_approval"].approval_id).status == ApprovalStatus.CONSUMED


def test_permanent_calendar_failure_preserves_mail_receipt_and_marks_partial(tmp_path):
    injector = FailureInjector()
    injector.add(
        ToolName.CALENDAR_CREATE_EVENT,
        FailureMode.PERMANENT_BEFORE_EFFECT,
    )
    graph, approvals, _journal, external = _reliable_graph(tmp_path, injector)
    run_id = "partial"
    config = {"configurable": {"thread_id": f"thread-{run_id}"}}
    paused = graph.invoke(_initial_state(run_id), config=config)

    completed = graph.invoke(
        Command(resume=_decision(paused["pending_approval"])),
        config=config,
    )

    assert completed["status"] == RunStatus.PARTIAL
    mail_result = next(
        result for result in completed["action_results"]
        if result.tool == ToolName.MAIL_SEND
    )
    calendar_result = next(
        result for result in completed["action_results"]
        if result.tool == ToolName.CALENDAR_CREATE_EVENT
    )
    assert mail_result.status == ActionStatus.SUCCEEDED
    assert mail_result.receipt is not None
    assert calendar_result.status == ActionStatus.FAILED
    assert calendar_result.retryable is False
    assert calendar_result.error_code == "TOOL_PERMANENT_FAILURE"
    assert external.count(ToolName.MAIL_SEND) == 1
    assert external.count(ToolName.CALENDAR_CREATE_EVENT) == 0
    # Not consumed: the exact approved payload remains auditable while the run
    # exposes a partial result. A permanent failure is not blindly retried.
    assert approvals.get(paused["pending_approval"].approval_id).status == ApprovalStatus.APPROVED


def test_explicit_retry_runs_only_failed_retryable_action(tmp_path):
    injector = FailureInjector()
    # The automatic retry budget is two attempts, so two queued transient
    # failures leave calendar FAILED + retryable while mail already succeeded.
    injector.add(
        ToolName.CALENDAR_CREATE_EVENT,
        FailureMode.TRANSIENT_BEFORE_EFFECT,
    )
    injector.add(
        ToolName.CALENDAR_CREATE_EVENT,
        FailureMode.TRANSIENT_BEFORE_EFFECT,
    )
    graph, approvals, _journal, external = _reliable_graph(tmp_path, injector)
    run_id = "explicit-retry"
    config = {"configurable": {"thread_id": f"thread-{run_id}"}}
    paused = graph.invoke(_initial_state(run_id), config=config)
    partial = graph.invoke(
        Command(resume=_decision(paused["pending_approval"])),
        config=config,
    )
    assert partial["status"] == RunStatus.PARTIAL
    assert external.count(ToolName.MAIL_SEND) == 1
    assert external.count(ToolName.CALENDAR_CREATE_EVENT) == 0

    # The compiled graph does not expose closure dependencies. Build a new
    # registry over the same durable journal/external DB; this models the API
    # retry path after a process restart.
    retry_registry, _retry_journal, _retry_external = _durable_registry(tmp_path)
    update = retry_failed_actions(partial, retry_registry, approvals)

    assert update["status"] == RunStatus.SUCCEEDED
    assert external.count(ToolName.MAIL_SEND) == 1
    assert external.count(ToolName.CALENDAR_CREATE_EVENT) == 1
    calendar_result = next(
        result for result in update["action_results"]
        if result.tool == ToolName.CALENDAR_CREATE_EVENT
    )
    assert calendar_result.attempt == 3
    assert approvals.get(paused["pending_approval"].approval_id).status == ApprovalStatus.CONSUMED
