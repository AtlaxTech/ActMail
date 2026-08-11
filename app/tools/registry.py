"""Authoritative tool registry and mock executors (TECH_DESIGN §7.1).

The model may suggest a risk level, but this registry owns the real one.  A
tool can only execute through this allowlist.  Module 5 intentionally keeps
the mock store in memory; Module 6 adds durable idempotency and retry records.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from typing import Callable

from app.domain.enums import ActionStatus, RiskLevel, ToolName
from app.domain.plan import PlannedAction
from app.domain.run import ActionResult
from app.tools.reliability import (
    ExecutionJournal,
    ExecutionStatus,
    FailureInjector,
    InMemoryExecutionJournal,
    RetryPolicy,
    ToolExecutionError,
)


def canonical_json(value: object) -> str:
    """Stable JSON: identical logical payloads produce identical bytes."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def stable_action_id(run_id: str, action: PlannedAction) -> str:
    payload = {
        "run_id": run_id,
        "ordinal": action.ordinal,
        "tool_args": action.tool_args.model_dump(mode="json"),
    }
    digest = hashlib.sha256(canonical_json(payload).encode()).hexdigest()
    return f"act_{digest[:16]}"


def idempotency_key_for(run_id: str, action: PlannedAction) -> str:
    action_id = stable_action_id(run_id, action)
    canonical_args = canonical_json(action.tool_args.model_dump(mode="json"))
    digest = hashlib.sha256(
        f"{run_id}:{action_id}:{canonical_args}".encode()
    ).hexdigest()
    return f"idem_{digest}"


@dataclass
class MockToolStore:
    drafts: list[dict] = field(default_factory=list)
    tasks: list[dict] = field(default_factory=list)
    messages: list[dict] = field(default_factory=list)
    calendar_events: list[dict] = field(default_factory=list)
    _by_key: dict[str, tuple[ToolName, dict]] = field(default_factory=dict)

    def lookup(self, tool: ToolName, idempotency_key: str) -> dict | None:
        stored = self._by_key.get(idempotency_key)
        if stored is None or stored[0] != tool:
            return None
        return stored[1]

    def put(self, tool: ToolName, idempotency_key: str, receipt: dict) -> dict:
        existing = self.lookup(tool, idempotency_key)
        if existing is not None:
            return existing
        self._by_key[idempotency_key] = (tool, receipt)
        collection = {
            ToolName.MAIL_SAVE_DRAFT: self.drafts,
            ToolName.TASK_CREATE: self.tasks,
            ToolName.MAIL_SEND: self.messages,
            ToolName.CALENDAR_CREATE_EVENT: self.calendar_events,
        }.get(tool)
        if collection is not None:
            collection.append(receipt)
        return receipt


@dataclass(frozen=True)
class ToolSpec:
    name: ToolName
    risk: RiskLevel
    approval_required: bool
    executor: Callable[[dict, str], dict]


class ToolRegistry:
    """The only route from a validated PlannedAction to a tool executor."""

    def __init__(
        self,
        store: MockToolStore | None = None,
        *,
        journal: ExecutionJournal | None = None,
        failure_injector: FailureInjector | None = None,
        max_attempts: int = 2,
        retry_policy: RetryPolicy | None = None,
    ) -> None:
        self.store = store or MockToolStore()
        self._journal = journal or InMemoryExecutionJournal()
        self._failure_injector = failure_injector or FailureInjector()
        self._retry_policy = retry_policy or RetryPolicy(max_attempts=max_attempts)
        self._specs = {
            ToolName.MAIL_SAVE_DRAFT: ToolSpec(
                ToolName.MAIL_SAVE_DRAFT, RiskLevel.LOW, False, self._save_draft
            ),
            ToolName.CALENDAR_FIND_SLOTS: ToolSpec(
                ToolName.CALENDAR_FIND_SLOTS, RiskLevel.LOW, False, self._find_slots
            ),
            ToolName.TASK_CREATE: ToolSpec(
                ToolName.TASK_CREATE, RiskLevel.MEDIUM, False, self._create_task
            ),
            ToolName.MAIL_SEND: ToolSpec(
                ToolName.MAIL_SEND, RiskLevel.HIGH, True, self._send_mail
            ),
            ToolName.CALENDAR_CREATE_EVENT: ToolSpec(
                ToolName.CALENDAR_CREATE_EVENT,
                RiskLevel.HIGH,
                True,
                self._create_event,
            ),
        }

    def spec_for(self, tool: ToolName | str) -> ToolSpec:
        return self._specs[ToolName(tool)]

    def authoritative_risk(self, tool: ToolName | str) -> RiskLevel:
        return self.spec_for(tool).risk

    def requires_approval(self, tool: ToolName | str) -> bool:
        return self.spec_for(tool).approval_required

    def execute(self, run_id: str, action: PlannedAction) -> ActionResult:
        tool = ToolName(action.tool_args.tool)
        spec = self.spec_for(tool)
        action_id = stable_action_id(run_id, action)
        args = action.tool_args.model_dump(mode="json")
        canonical_args = canonical_json(args)
        idempotency_key = idempotency_key_for(run_id, action)

        existing = self._journal.get(idempotency_key)
        if existing and existing.status == ExecutionStatus.SUCCEEDED:
            return self._success_result(action, existing, deduplicated=True)
        if (
            existing
            and existing.status == ExecutionStatus.FAILED
            and not existing.retryable
        ):
            return ActionResult(
                action_id=action_id,
                ordinal=action.ordinal,
                tool=tool,
                status=ActionStatus.FAILED,
                error="previous permanent failure; retry denied",
                error_code=existing.error_code,
                retryable=False,
                idempotency_key=idempotency_key,
                attempt=existing.attempt,
                deduplicated=True,
            )
        if existing and existing.status == ExecutionStatus.RUNNING:
            external = self.store.lookup(tool, idempotency_key)
            if external is not None:
                recovered = self._journal.succeed(idempotency_key, external)
                return self._success_result(action, recovered, deduplicated=True)

        while True:
            record = self._journal.begin(
                idempotency_key=idempotency_key,
                run_id=run_id,
                action_id=action_id,
                tool=tool,
                canonical_args=canonical_args,
            )
            try:
                self._failure_injector.before(tool)
                receipt = spec.executor(args, idempotency_key)
                self._failure_injector.after(tool)
            except ToolExecutionError as exc:
                failed = self._journal.fail(
                    idempotency_key,
                    error_code=exc.code,
                    retryable=exc.retryable,
                )
                if (
                    exc.retryable
                    and failed.attempt < self._retry_policy.max_attempts
                ):
                    self._retry_policy.wait_after(failed.attempt)
                    continue
                return ActionResult(
                    action_id=action_id,
                    ordinal=action.ordinal,
                    tool=tool,
                    status=ActionStatus.FAILED,
                    error=str(exc),
                    error_code=exc.code,
                    retryable=exc.retryable,
                    idempotency_key=idempotency_key,
                    attempt=failed.attempt,
                )
            succeeded = self._journal.succeed(idempotency_key, receipt)
            return self._success_result(action, succeeded)

    def awaiting_result(self, run_id: str, action: PlannedAction) -> ActionResult:
        return ActionResult(
            action_id=stable_action_id(run_id, action),
            ordinal=action.ordinal,
            tool=ToolName(action.tool_args.tool),
            status=ActionStatus.AWAITING_APPROVAL,
        )

    def _success_result(self, action, record, *, deduplicated: bool = False):
        return ActionResult(
            action_id=record.action_id,
            ordinal=action.ordinal,
            tool=record.tool,
            status=ActionStatus.SUCCEEDED,
            receipt=record.receipt,
            idempotency_key=record.idempotency_key,
            attempt=record.attempt,
            deduplicated=deduplicated,
        )

    def _save_draft(self, args: dict, idempotency_key: str) -> dict:
        receipt = {
            "draft_id": f"draft_{uuid.uuid4().hex[:10]}",
            "to": args["to"],
            "subject": args["subject"],
        }
        return self.store.put(ToolName.MAIL_SAVE_DRAFT, idempotency_key, receipt)

    def _find_slots(self, args: dict, idempotency_key: str) -> dict:
        return {
            "slots": [
                {
                    "start": "2026-08-18T14:00:00Z",
                    "end": "2026-08-18T14:30:00Z",
                }
            ]
        }

    def _create_task(self, args: dict, idempotency_key: str) -> dict:
        receipt = {
            "task_id": f"task_{uuid.uuid4().hex[:10]}",
            "title": args["title"],
        }
        return self.store.put(ToolName.TASK_CREATE, idempotency_key, receipt)

    def _send_mail(self, args: dict, idempotency_key: str) -> dict:
        receipt = {
            "message_id": f"msg_{uuid.uuid4().hex[:10]}",
            "to": args["to"],
            "subject": args["subject"],
        }
        return self.store.put(ToolName.MAIL_SEND, idempotency_key, receipt)

    def _create_event(self, args: dict, idempotency_key: str) -> dict:
        receipt = {
            "event_id": f"evt_{uuid.uuid4().hex[:10]}",
            "title": args["title"],
            "start": args["start"],
            "end": args["end"],
            "participants": args["participants"],
        }
        return self.store.put(
            ToolName.CALENDAR_CREATE_EVENT,
            idempotency_key,
            receipt,
        )
