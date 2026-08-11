"""Tool registry + safe executors (TECH_DESIGN §7.1, §7.2).

Module 4 scope: execute LOW + MEDIUM risk tools (demo-auto per §7.1).
HIGH-risk actions are SKIPPED here — module 5 adds permission_gate /
interrupt / approve-reject for them. Executors are mock side effects
(deterministic, offline, no real external writes).

Key invariant (TECH_DESIGN §7.2): the registry owns the AUTHORITATIVE risk.
The model's `model_risk` is advisory only and can never downgrade what the
registry says.
"""
from __future__ import annotations

import uuid

from app.domain.actions import (
    CalendarFindSlotsArgs,
    MailSaveDraftArgs,
    TaskCreateArgs,
)
from app.domain.enums import ActionStatus, RiskLevel, ToolName
from app.domain.plan import PlannedAction
from app.domain.run import ActionResult


def _exec_save_draft(args: MailSaveDraftArgs) -> dict:
    return {"draft_id": f"draft_{uuid.uuid4().hex[:10]}", "to": args.to, "subject": args.subject}


def _exec_find_slots(args: CalendarFindSlotsArgs) -> dict:
    return {"slots": [{"start": "2026-08-12T14:00:00", "end": "2026-08-12T14:30:00"}]}


def _exec_create_task(args: TaskCreateArgs) -> dict:
    return {"task_id": f"task_{uuid.uuid4().hex[:10]}", "title": args.title}


# ToolName -> (authoritative risk, approval_required, executor or None)
_TOOL_REGISTRY: dict[ToolName, tuple] = {
    ToolName.MAIL_SAVE_DRAFT: (RiskLevel.LOW, False, _exec_save_draft),
    ToolName.CALENDAR_FIND_SLOTS: (RiskLevel.LOW, False, _exec_find_slots),
    ToolName.TASK_CREATE: (RiskLevel.MEDIUM, False, _exec_create_task),
    ToolName.MAIL_SEND: (RiskLevel.HIGH, True, None),
    ToolName.CALENDAR_CREATE_EVENT: (RiskLevel.HIGH, True, None),
}


def authoritative_risk(tool: ToolName) -> RiskLevel:
    """Registry owns the authoritative risk (TECH_DESIGN §7.2).

    The model's model_risk is advisory only and CANNOT downgrade this.
    """
    return _TOOL_REGISTRY[tool][0]


def execute_safe(action: PlannedAction) -> ActionResult:
    """Execute one action if LOW/MEDIUM risk; SKIP if HIGH.

    Module 4 invariant: no HIGH-risk side effect without approval wiring
    (that wiring lands in module 5's permission_gate). This keeps module 4
    inside "safe tool execution" — only reversible/local writes run.
    """
    tool = ToolName(action.tool_args.tool)
    risk, _approval_required, executor = _TOOL_REGISTRY[tool]
    action_id = f"act_{uuid.uuid4().hex[:10]}"
    if risk == RiskLevel.HIGH or executor is None:
        return ActionResult(
            action_id=action_id,
            ordinal=action.ordinal,
            tool=tool,
            status=ActionStatus.SKIPPED,
            error=f"risk={risk.value} requires approval (module 5)",
        )
    receipt = executor(action.tool_args)
    return ActionResult(
        action_id=action_id,
        ordinal=action.ordinal,
        tool=tool,
        status=ActionStatus.SUCCEEDED,
        receipt=receipt,
    )
