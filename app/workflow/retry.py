"""Retry only failed, retryable actions while preserving prior receipts."""
from __future__ import annotations

from app.domain.enums import ActionStatus, RunStatus
from app.tools.registry import stable_action_id


def retry_failed_actions(state: dict, registry, approval_repository) -> dict:
    """Return a partial state update for an explicit retry request.

    Successful actions are never called again.  Only ActionResults marked
    FAILED + retryable are matched back to their PlannedAction by stable ID.
    The registry still enforces the same idempotency key, so a crash-recovered
    action cannot create a duplicate even if its local status was stale.
    """
    current_results = list(state.get("action_results", []))
    retry_ids = {
        result.action_id
        for result in current_results
        if result.status == ActionStatus.FAILED and result.retryable
    }
    if not retry_ids:
        return {
            "action_results": current_results,
            "status": state["status"],
            "pending_approval": state.get("pending_approval"),
        }

    replacements = {}
    for action in state["plan"].actions:
        action_id = stable_action_id(state["run_id"], action)
        if action_id in retry_ids:
            replacements[action_id] = registry.execute(state["run_id"], action)

    results = [
        replacements.get(result.action_id, result)
        for result in current_results
    ]
    any_failed = any(result.status == ActionStatus.FAILED for result in results)
    any_succeeded = any(result.status == ActionStatus.SUCCEEDED for result in results)
    if any_failed and any_succeeded:
        status = RunStatus.PARTIAL
    elif any_failed:
        status = RunStatus.FAILED
    else:
        status = RunStatus.SUCCEEDED

    request = state.get("pending_approval")
    if status == RunStatus.SUCCEEDED and request is not None:
        request = approval_repository.mark_consumed(request.approval_id)
    return {
        "action_results": sorted(results, key=lambda result: result.ordinal),
        "status": status,
        "pending_approval": request,
    }
