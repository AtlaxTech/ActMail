"""ActMail application use cases.

The service owns run identity, active-run rules, graph invocation, durable
projection, and trace recording.  FastAPI is intentionally absent here: HTTP
is one adapter, not the business workflow.
"""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import Any

from langgraph.types import Command
from pydantic import BaseModel

from app.domain.approval import ApprovalDecision
from app.domain.enums import ApprovalDecisionValue, RunStatus
from app.domain.run import UsageSummary
from app.observability.tracing import TraceRecorder
from app.workflow.retry import retry_failed_actions


class ApplicationError(Exception):
    code = "APPLICATION_ERROR"
    retryable = False

    def __init__(self, message: str, *, run_id: str | None = None) -> None:
        super().__init__(message)
        self.run_id = run_id


class RunNotFound(ApplicationError):
    code = "RUN_NOT_FOUND"


class ActiveRunConflict(ApplicationError):
    code = "ACTIVE_RUN_EXISTS"


class InvalidRunState(ApplicationError):
    code = "INVALID_RUN_STATE"


def to_jsonable(value: Any) -> Any:
    """Convert graph values to stable JSON without importing FastAPI."""
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    return value


class ActMailService:
    def __init__(
        self,
        *,
        email_repository,
        run_repository,
        memory_store,
        graph,
        registry,
        approval_repository,
    ) -> None:
        self._emails = email_repository
        self._runs = run_repository
        self._memory = memory_store
        self._graph = graph
        self._registry = registry
        self._approvals = approval_repository
        self._traces = TraceRecorder(run_repository)

    def list_emails(self) -> list[dict]:
        return [email.model_dump(mode="json") for email in self._emails.list()]

    def get_email(self, email_id: str) -> dict:
        return self._emails.get(email_id).model_dump(mode="json")

    def create_run(self, *, email_id: str, user_id: str) -> dict:
        self._emails.get(email_id)  # fail before creating an orphan run
        active = self._runs.active_for_email(email_id)
        if active is not None:
            raise ActiveRunConflict(
                f"email already has active run {active.run_id}",
                run_id=active.run_id,
            )

        run_id = f"run_{uuid.uuid4().hex[:16]}"
        thread_id = f"thread_{run_id}"
        initial = {
            "run_id": run_id,
            "thread_id": thread_id,
            "user_id": user_id,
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
        self._runs.create(
            run_id=run_id,
            thread_id=thread_id,
            user_id=user_id,
            email_id=email_id,
            state=to_jsonable(initial),
        )
        self._stream_graph(initial, run_id=run_id, thread_id=thread_id)
        return self.get_run(run_id)

    def decide(
        self,
        *,
        run_id: str,
        approval_id: str,
        payload_hash: str,
        decision: ApprovalDecisionValue | str,
    ) -> dict:
        projection = self._require_run(run_id)
        state = projection.state
        existing = state.get("approval_decision")
        if existing is not None:
            # Safe duplicate submission: only the exact same decision is
            # idempotent.  A contradictory second click is rejected.
            if (
                existing.get("approval_id") == approval_id
                and existing.get("payload_hash") == payload_hash
                and existing.get("decision") == str(decision)
            ):
                return self.get_run(run_id)
            raise InvalidRunState("run already has a different approval decision", run_id=run_id)
        if projection.status != RunStatus.AWAITING_APPROVAL:
            raise InvalidRunState(
                f"run is {projection.status.value}, not awaiting approval",
                run_id=run_id,
            )

        approved = ApprovalDecision(
            approval_id=approval_id,
            run_id=run_id,
            payload_hash=payload_hash,
            decision=decision,
            decided_at=datetime.now(UTC),
        )
        self._stream_graph(
            Command(resume=approved.model_dump(mode="json")),
            run_id=run_id,
            thread_id=projection.thread_id,
        )
        return self.get_run(run_id)

    def retry(self, run_id: str) -> dict:
        projection = self._require_run(run_id)
        if projection.status not in {RunStatus.PARTIAL, RunStatus.FAILED}:
            raise InvalidRunState(
                f"run is {projection.status.value}; only failed runs can retry",
                run_id=run_id,
            )
        config = self._config(projection.thread_id)
        snapshot = self._graph.get_state(config)
        state = dict(snapshot.values)
        started = datetime.now(UTC)
        update = retry_failed_actions(state, self._registry, self._approvals)
        self._graph.update_state(config, update)
        completed = datetime.now(UTC)
        sequence = len(self._runs.events(run_id)) + 1
        self._traces.record(
            run_id=run_id,
            sequence=sequence,
            node="retry_failed_actions",
            started_at=started,
            ended_at=completed,
            status="completed",
            event_type="run.retry",
            details={
                "result_status": to_jsonable(update["status"]),
                "retried_count": sum(
                    1
                    for result in update.get("action_results", [])
                    if result.attempt > 1
                ),
            },
        )
        merged = {**state, **update}
        self._runs.save_state(run_id, to_jsonable(merged))
        return self.get_run(run_id)

    def get_run(self, run_id: str) -> dict:
        projection = self._require_run(run_id)
        return {
            **projection.model_dump(mode="json"),
            "events": [
                event.model_dump(mode="json")
                for event in self._runs.events(run_id)
            ],
            "summary": self._runs.summary(run_id).model_dump(mode="json"),
        }

    def events(self, run_id: str) -> list[dict]:
        self._require_run(run_id)
        return [event.model_dump(mode="json") for event in self._runs.events(run_id)]

    def list_memories(self, user_id: str) -> list[dict]:
        return [
            memory.model_dump(mode="json")
            for memory in self._memory.list_for_user(user_id)
        ]

    def confirm_memory(self, *, user_id: str, content: str) -> dict:
        return self._memory.persist(user_id, content).model_dump(mode="json")

    def _stream_graph(self, input_value, *, run_id: str, thread_id: str) -> None:
        sequence = len(self._runs.events(run_id))
        node_started = datetime.now(UTC)
        try:
            for update in self._graph.stream(
                input_value,
                config=self._config(thread_id),
                stream_mode="updates",
            ):
                ended = datetime.now(UTC)
                for node, payload in update.items():
                    sequence += 1
                    if node == "__interrupt__":
                        details = {"reason": "exact approval required"}
                        event_type = "workflow.interrupted"
                        status = "waiting"
                        public_node = "await_approval"
                    else:
                        details = self._redacted_details(payload)
                        event_type = "node.completed"
                        status = "completed"
                        public_node = node
                    self._traces.record(
                        run_id=run_id,
                        sequence=sequence,
                        node=public_node,
                        started_at=node_started,
                        ended_at=ended,
                        status=status,
                        event_type=event_type,
                        details=details,
                    )
                    node_started = ended
        except Exception as exc:
            ended = datetime.now(UTC)
            sequence += 1
            self._traces.record(
                run_id=run_id,
                sequence=sequence,
                node="workflow",
                started_at=node_started,
                ended_at=ended,
                status="failed",
                event_type="workflow.error",
                details={"error_type": type(exc).__name__},
            )
            raise

        snapshot = self._graph.get_state(self._config(thread_id))
        self._runs.save_state(run_id, to_jsonable(dict(snapshot.values)))

    @staticmethod
    def _redacted_details(payload: object) -> dict:
        if not isinstance(payload, dict):
            return {}
        details: dict[str, object] = {}
        if "status" in payload:
            details["run_status"] = to_jsonable(payload["status"])
        if "context_hits" in payload:
            details["context_count"] = len(payload["context_hits"])
            details["source_ids"] = [hit.source_id for hit in payload["context_hits"]]
        if "action_results" in payload:
            details["actions"] = [
                {
                    "tool": to_jsonable(result.tool),
                    "status": to_jsonable(result.status),
                    "attempt": result.attempt,
                }
                for result in payload["action_results"]
            ]
        if "plan_denied_reason" in payload and payload["plan_denied_reason"]:
            details["plan_denied"] = True
        return details

    def _require_run(self, run_id: str):
        projection = self._runs.get(run_id)
        if projection is None:
            raise RunNotFound(f"run {run_id} does not exist", run_id=run_id)
        return projection

    @staticmethod
    def _config(thread_id: str) -> dict:
        return {"configurable": {"thread_id": thread_id}}
