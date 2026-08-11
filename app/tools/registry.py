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


@dataclass
class MockToolStore:
    drafts: list[dict] = field(default_factory=list)
    tasks: list[dict] = field(default_factory=list)
    messages: list[dict] = field(default_factory=list)
    calendar_events: list[dict] = field(default_factory=list)


@dataclass(frozen=True)
class ToolSpec:
    name: ToolName
    risk: RiskLevel
    approval_required: bool
    executor: Callable[[dict], dict]


class ToolRegistry:
    """The only route from a validated PlannedAction to a tool executor."""

    def __init__(self, store: MockToolStore | None = None) -> None:
        self.store = store or MockToolStore()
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
        receipt = spec.executor(action.tool_args.model_dump(mode="json"))
        return ActionResult(
            action_id=action_id,
            ordinal=action.ordinal,
            tool=tool,
            status=ActionStatus.SUCCEEDED,
            receipt=receipt,
        )

    def awaiting_result(self, run_id: str, action: PlannedAction) -> ActionResult:
        return ActionResult(
            action_id=stable_action_id(run_id, action),
            ordinal=action.ordinal,
            tool=ToolName(action.tool_args.tool),
            status=ActionStatus.AWAITING_APPROVAL,
        )

    def _save_draft(self, args: dict) -> dict:
        receipt = {
            "draft_id": f"draft_{uuid.uuid4().hex[:10]}",
            "to": args["to"],
            "subject": args["subject"],
        }
        self.store.drafts.append(receipt)
        return receipt

    def _find_slots(self, args: dict) -> dict:
        return {
            "slots": [
                {
                    "start": "2026-08-18T14:00:00Z",
                    "end": "2026-08-18T14:30:00Z",
                }
            ]
        }

    def _create_task(self, args: dict) -> dict:
        receipt = {
            "task_id": f"task_{uuid.uuid4().hex[:10]}",
            "title": args["title"],
        }
        self.store.tasks.append(receipt)
        return receipt

    def _send_mail(self, args: dict) -> dict:
        receipt = {
            "message_id": f"msg_{uuid.uuid4().hex[:10]}",
            "to": args["to"],
            "subject": args["subject"],
        }
        self.store.messages.append(receipt)
        return receipt

    def _create_event(self, args: dict) -> dict:
        receipt = {
            "event_id": f"evt_{uuid.uuid4().hex[:10]}",
            "title": args["title"],
            "start": args["start"],
            "end": args["end"],
            "participants": args["participants"],
        }
        self.store.calendar_events.append(receipt)
        return receipt
