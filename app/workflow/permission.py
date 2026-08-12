"""Deterministic permission policy (TECH_DESIGN §7.2).

The policy validates an exact decision against the request stored in graph
state.  It never trusts the model's risk field; ToolRegistry owns risk.
"""
from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from app.domain.approval import ApprovalAction, ApprovalDecision, ApprovalRequest
from app.domain.enums import ApprovalStatus
from app.domain.plan import AgentPlan, PlannedAction
from app.tools.registry import ToolRegistry, canonical_json, stable_action_id


class InvalidApprovalDecision(Exception):
    pass


class PermissionPolicy:
    def __init__(self, registry: ToolRegistry) -> None:
        self._registry = registry

    def risky_actions(self, plan: AgentPlan) -> list[PlannedAction]:
        return [
            action
            for action in plan.actions
            if self._registry.requires_approval(action.tool_args.tool)
        ]

    def build_request(self, run_id: str, plan: AgentPlan) -> ApprovalRequest | None:
        risky = self.risky_actions(plan)
        if not risky:
            return None
        actions = [
            ApprovalAction(
                action_id=stable_action_id(run_id, action),
                ordinal=action.ordinal,
                tool=action.tool_args.tool,
                args=action.tool_args.model_dump(mode="json"),
                risk=self._registry.authoritative_risk(action.tool_args.tool),
                purpose=action.purpose,
            )
            for action in risky
        ]
        payload = {
            "run_id": run_id,
            "actions": [action.model_dump(mode="json") for action in actions],
        }
        payload_hash = hashlib.sha256(canonical_json(payload).encode()).hexdigest()
        return ApprovalRequest(
            approval_id=f"apr_{payload_hash[:16]}",
            run_id=run_id,
            payload_hash=payload_hash,
            actions=actions,
            created_at=datetime.now(UTC),
            status=ApprovalStatus.PENDING,
        )

    def validate(self, request: ApprovalRequest, decision: ApprovalDecision) -> None:
        if request.status != ApprovalStatus.PENDING:
            raise InvalidApprovalDecision(
                f"approval request is {request.status.value}, not pending"
            )
        if decision.approval_id != request.approval_id:
            raise InvalidApprovalDecision("approval_id does not match pending request")
        if decision.run_id != request.run_id:
            raise InvalidApprovalDecision("run_id does not match pending request")
        if decision.payload_hash != request.payload_hash:
            raise InvalidApprovalDecision("payload_hash does not match displayed actions")
