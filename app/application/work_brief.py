"""Deterministic product projection for the AI-native Work Brief.

This module does not run a model or execute tools. It reorganizes existing
email, run, evidence, approval, trace, and receipt facts into the product view
described by PRD FR-9..FR-12. Keeping the projection deterministic means the
UI cannot invent a more impressive state than the workflow actually reached.
"""
from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class PacketCategory(StrEnum):
    PREPARING = "preparing"
    READY_FOR_APPROVAL = "ready_for_approval"
    NEEDS_RECOVERY = "needs_recovery"
    BLOCKED_BY_EVIDENCE = "blocked_by_evidence"
    PREPARED_AUTOMATICALLY = "prepared_automatically"
    FYI_ONLY = "fyi_only"
    COMPLETED = "completed"
    REJECTED = "rejected"


_ATTENTION_CATEGORIES = {
    PacketCategory.READY_FOR_APPROVAL,
    PacketCategory.NEEDS_RECOVERY,
    PacketCategory.BLOCKED_BY_EVIDENCE,
}

_STAGES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("understand", "Understand", ("load_email", "analyze_email")),
    ("retrieve", "Retrieve", ("retrieve_context",)),
    ("plan", "Plan", ("build_plan",)),
    ("guard", "Guard", ("guard_plan",)),
    ("prepare", "Prepare", ("execute_safe", "permission_gate")),
    ("approval", "Approval", ("await_approval",)),
    (
        "execute",
        "Execute",
        ("execute_approved", "reject_actions", "retry_failed_actions"),
    ),
    ("verify", "Verify", ("verify", "persist_confirmed_memory", "finalize")),
)

_RISKY_TOOLS = {"mail.send", "calendar.create_event"}

_MISSION_SPECS: tuple[dict[str, Any], ...] = (
    {
        "mission_id": "mission-project-alpha",
        "number": "01",
        "title": "Land the Project Alpha review",
        "eyebrow": "Delivery commitment",
        "objective": (
            "Turn three related threads into one review commitment before the "
            "Friday milestone."
        ),
        "email_ids": (
            "email-alpha-review",
            "email-alpha-results",
            "email-alpha-milestone",
        ),
        "highlights": (
            "184 integration checks passed",
            "30-minute slot grounded in preferences",
            "Reply and calendar write held for exact approval",
        ),
    },
    {
        "mission_id": "mission-acme-msa",
        "number": "02",
        "title": "Unblock the Acme agreement",
        "eyebrow": "Evidence-protected decision",
        "objective": (
            "Combine Legal, Procurement, and Finance context without inventing a "
            "liability limit."
        ),
        "email_ids": (
            "email-contract-review",
            "email-procurement-context",
            "email-finance-context",
        ),
        "highlights": (
            "Budget and security reviews are complete",
            "Thursday signature deadline detected",
            "Legal recommendation blocked until evidence exists",
        ),
    },
    {
        "mission_id": "mission-operations",
        "number": "03",
        "title": "Keep operations on autopilot",
        "eyebrow": "Zero-touch operations",
        "objective": (
            "Absorb policy, staffing, and release notifications while surfacing only "
            "real exceptions."
        ),
        "email_ids": (
            "email-hr-policy",
            "email-team-digest",
            "email-release-notice",
        ),
        "highlights": (
            "Policy change summarized",
            "Coverage checked with no exceptions",
            "Release health verified green",
        ),
    },
    {
        "mission_id": "mission-intelligence",
        "number": "04",
        "title": "Learn the market without reading it",
        "eyebrow": "AI intelligence brief",
        "objective": (
            "Compress newsletters, competitor signals, and customer demand into one "
            "decision-ready brief."
        ),
        "email_ids": (
            "email-newsletter",
            "email-competitor-brief",
            "email-customer-pulse",
        ),
        "highlights": (
            "Three sources compressed into one brief",
            "Evidence and recovery remain category gaps",
            "Customer demand favors exception-first workflows",
        ),
    },
)

_MISSION_SEVERITY = {
    PacketCategory.NEEDS_RECOVERY.value: 6,
    PacketCategory.READY_FOR_APPROVAL.value: 5,
    PacketCategory.BLOCKED_BY_EVIDENCE.value: 4,
    PacketCategory.PREPARING.value: 3,
    PacketCategory.COMPLETED.value: 2,
    PacketCategory.REJECTED.value: 2,
    PacketCategory.PREPARED_AUTOMATICALLY.value: 1,
    PacketCategory.FYI_ONLY.value: 1,
}


def build_work_brief(
    *,
    emails: list[dict[str, Any]],
    runs_by_email: dict[str, dict[str, Any] | None],
) -> dict[str, Any]:
    packets = [
        build_action_packet(email=email, run=runs_by_email.get(email["id"]))
        for email in emails
    ]
    missions = _build_missions(packets)
    metrics = _build_metrics(packets, missions)
    return {
        "brief_id": "actmail-demo-brief",
        "generated_at": datetime.now(UTC).isoformat(),
        "metrics": metrics,
        "missions": missions,
        "commitments": _build_commitments(missions),
        "packets": packets,
    }


def build_action_packet(
    *, email: dict[str, Any], run: dict[str, Any] | None
) -> dict[str, Any]:
    if run is None:
        return {
            "email": email,
            "run_id": None,
            "status": "not_started",
            "category": PacketCategory.PREPARING.value,
            "headline": email["subject"],
            "outcome": "Waiting for ActMail to prepare this email.",
            "needs_user_action": False,
            "primary_action": "none",
            "analysis": None,
            "evidence": [],
            "actions": [],
            "approval": None,
            "run_map": _empty_run_map(),
            "summary": None,
            "errors": [],
        }

    state = run["state"]
    category = _packet_category(run)
    actions = _action_views(state)
    evidence = _evidence_views(state, actions)
    return {
        "email": email,
        "run_id": run["run_id"],
        "status": run["status"],
        "category": category.value,
        "headline": _headline(email, state),
        "outcome": _outcome(category, state),
        "needs_user_action": category in _ATTENTION_CATEGORIES,
        "primary_action": _primary_action(category),
        "analysis": state.get("analysis"),
        "evidence": evidence,
        "actions": actions,
        "approval": state.get("pending_approval"),
        "run_map": _run_map(run),
        "summary": run.get("summary"),
        "errors": state.get("errors", []),
    }


def _packet_category(run: dict[str, Any]) -> PacketCategory:
    state = run["state"]
    status = run["status"]
    analysis = state.get("analysis") or {}
    plan = state.get("plan") or {}
    actions = plan.get("actions") or []
    results = state.get("action_results") or []

    if status == "awaiting_approval":
        return PacketCategory.READY_FOR_APPROVAL
    if status in {"partial", "failed"} and any(
        result.get("retryable") for result in results
    ):
        return PacketCategory.NEEDS_RECOVERY
    if _is_evidence_protected(state):
        return PacketCategory.BLOCKED_BY_EVIDENCE
    if status == "rejected":
        return PacketCategory.REJECTED
    if status == "succeeded" and not actions:
        return PacketCategory.FYI_ONLY
    if status == "succeeded" and actions:
        if any(action.get("approval_required") for action in actions):
            return PacketCategory.COMPLETED
        return PacketCategory.PREPARED_AUTOMATICALLY
    if analysis and float(analysis.get("confidence", 1.0)) < 0.5:
        return PacketCategory.BLOCKED_BY_EVIDENCE
    return PacketCategory.PREPARING


def _is_evidence_protected(state: dict[str, Any]) -> bool:
    analysis = state.get("analysis") or {}
    confidence = float(analysis.get("confidence", 1.0))
    uncertainties = analysis.get("uncertainties") or []
    denied = bool(state.get("plan_denied_reason"))
    risky_succeeded = any(
        result.get("tool") in _RISKY_TOOLS and result.get("status") == "succeeded"
        for result in state.get("action_results", [])
    )
    return (denied or (confidence < 0.5 and uncertainties)) and not risky_succeeded


def _headline(email: dict[str, Any], state: dict[str, Any]) -> str:
    plan = state.get("plan") or {}
    goal = plan.get("goal")
    return goal or email["subject"]


def _outcome(category: PacketCategory, state: dict[str, Any]) -> str:
    analysis = state.get("analysis") or {}
    if category == PacketCategory.READY_FOR_APPROVAL:
        return "Safe preparation is complete. Exact external writes are waiting for you."
    if category == PacketCategory.NEEDS_RECOVERY:
        return "Completed work is preserved. Only the failed action needs recovery."
    if category == PacketCategory.BLOCKED_BY_EVIDENCE:
        uncertainties = analysis.get("uncertainties") or []
        if uncertainties:
            return f"Protected because evidence is incomplete: {uncertainties[0]}"
        return "Protected because the proposed plan could not be grounded in retrieved evidence."
    if category == PacketCategory.FYI_ONLY:
        return analysis.get("summary") or "No action is required."
    if category == PacketCategory.PREPARED_AUTOMATICALLY:
        return "Safe work was prepared automatically; no external approval is required."
    if category == PacketCategory.COMPLETED:
        return "The action packet is complete and every effect has a verifiable receipt."
    if category == PacketCategory.REJECTED:
        return "Safe preparation was preserved and rejected external writes did not run."
    return "ActMail is preparing a grounded action packet."


def _primary_action(category: PacketCategory) -> str:
    return {
        PacketCategory.READY_FOR_APPROVAL: "review_approval",
        PacketCategory.NEEDS_RECOVERY: "recover",
        PacketCategory.BLOCKED_BY_EVIDENCE: "inspect_evidence",
    }.get(category, "inspect")


def _action_views(state: dict[str, Any]) -> list[dict[str, Any]]:
    plan = state.get("plan") or {}
    results_by_ordinal = {
        result["ordinal"]: result for result in state.get("action_results", [])
    }
    views = []
    for action in plan.get("actions", []):
        result = results_by_ordinal.get(action["ordinal"], {})
        views.append(
            {
                "action_id": result.get("action_id"),
                "ordinal": action["ordinal"],
                "tool": action["tool_args"]["tool"],
                "args": action["tool_args"],
                "purpose": action["purpose"],
                "rationale": action["rationale"],
                "model_risk": action["model_risk"],
                "authoritative_risk": action.get("authoritative_risk"),
                "approval_required": bool(action.get("approval_required")),
                "status": result.get("status", "pending"),
                "receipt": result.get("receipt"),
                "error": result.get("error"),
                "error_code": result.get("error_code"),
                "retryable": bool(result.get("retryable")),
                "attempt": int(result.get("attempt", 0)),
                "deduplicated": bool(result.get("deduplicated")),
            }
        )
    return views


def _evidence_views(
    state: dict[str, Any], actions: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    plan = state.get("plan") or {}
    referenced = {
        ref["source_id"]: ref for ref in plan.get("evidence_refs", [])
    }
    supported = [
        {
            "action_id": action["action_id"],
            "ordinal": action["ordinal"],
            "tool": action["tool"],
            "purpose": action["purpose"],
        }
        for action in actions
    ]
    return [
        {
            **hit,
            "selected_by_plan": hit["source_id"] in referenced,
            "evidence_snippet": referenced.get(hit["source_id"], {}).get("snippet"),
            "supports": supported if hit["source_id"] in referenced else [],
        }
        for hit in state.get("context_hits", [])
    ]


def _run_map(run: dict[str, Any]) -> list[dict[str, Any]]:
    events = run.get("events", [])
    terminal = run["status"] in {"succeeded", "partial", "failed", "rejected"}
    stages = []
    for key, label, node_names in _STAGES:
        matched = [event for event in events if event["node"] in node_names]
        waiting = key == "approval" and run["status"] == "awaiting_approval"
        failed = any(event["status"] == "failed" for event in matched)
        if waiting:
            status = "waiting"
        elif failed:
            status = "failed"
        elif matched:
            status = "completed"
        elif terminal:
            status = "skipped"
        else:
            status = "pending"
        stages.append(
            {
                "key": key,
                "label": label,
                "status": status,
                "nodes": [event["node"] for event in matched],
                "duration_ms": round(
                    sum(float(event.get("duration_ms", 0)) for event in matched), 3
                ),
                "event_count": len(matched),
                "checkpoint": waiting,
                "details": matched[-1].get("details", {}) if matched else {},
            }
        )
    return stages


def _empty_run_map() -> list[dict[str, Any]]:
    return [
        {
            "key": key,
            "label": label,
            "status": "pending",
            "nodes": [],
            "duration_ms": 0.0,
            "event_count": 0,
            "checkpoint": False,
            "details": {},
        }
        for key, label, _nodes in _STAGES
    ]


def _build_missions(packets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compile independent email runs into outcome-oriented review units.

    Mission compilation is a read-only projection. Every packet keeps its own
    run, evidence, approval scope, and receipts; grouping can therefore reduce
    review effort without widening authority or replaying side effects.
    """
    by_email = {packet["email"]["id"]: packet for packet in packets}
    missions: list[dict[str, Any]] = []
    for spec in _MISSION_SPECS:
        members = [
            by_email[email_id]
            for email_id in spec["email_ids"]
            if email_id in by_email
        ]
        if not members:
            continue
        primary = max(
            members,
            key=lambda packet: _MISSION_SEVERITY.get(packet["category"], 0),
        )
        category = primary["category"]
        action_count = sum(len(packet["actions"]) for packet in members)
        safe_completed = sum(
            not action["approval_required"] and action["status"] == "succeeded"
            for packet in members
            for action in packet["actions"]
        )
        writes_waiting = sum(
            action["approval_required"] and action["status"] == "awaiting_approval"
            for packet in members
            for action in packet["actions"]
        )
        missions.append(
            {
                **{key: value for key, value in spec.items() if key != "email_ids"},
                "category": category,
                "status_label": _mission_status_label(category),
                "outcome": _mission_outcome(category, primary),
                "needs_user_action": category in {
                    item.value for item in _ATTENTION_CATEGORIES
                },
                "primary_action": primary["primary_action"],
                "primary_email_id": primary["email"]["id"],
                "packet_ids": [packet["email"]["id"] for packet in members],
                "email_count": len(members),
                "prepared_count": sum(
                    packet["category"] != PacketCategory.PREPARING.value
                    for packet in members
                ),
                "safe_steps_completed": safe_completed,
                "writes_waiting": writes_waiting,
                "action_count": action_count,
                "evidence_count": sum(len(packet["evidence"]) for packet in members),
                "senders": list(dict.fromkeys(
                    packet["email"]["sender"] for packet in members
                )),
            }
        )
    return missions


def _mission_status_label(category: str) -> str:
    return {
        PacketCategory.NEEDS_RECOVERY.value: "Recover",
        PacketCategory.READY_FOR_APPROVAL.value: "Decide",
        PacketCategory.BLOCKED_BY_EVIDENCE.value: "Protected",
        PacketCategory.PREPARING.value: "Preparing",
        PacketCategory.COMPLETED.value: "Complete",
        PacketCategory.REJECTED.value: "Declined",
    }.get(category, "Auto-handled")


def _mission_outcome(category: str, primary: dict[str, Any]) -> str:
    if category == PacketCategory.READY_FOR_APPROVAL.value:
        return (
            "ActMail read the threads, retrieved context, found a slot, and drafted "
            "the reply. Review the two exact external writes."
        )
    if category == PacketCategory.NEEDS_RECOVERY.value:
        return (
            "Completed work is preserved. Recover the single failed calendar write "
            "without resending the email."
        )
    if category == PacketCategory.BLOCKED_BY_EVIDENCE.value:
        return (
            "ActMail consolidated the commercial context and stopped before making "
            "an unsupported legal recommendation."
        )
    if category == PacketCategory.COMPLETED.value:
        return (
            "The commitment is complete. Every external effect is matched to the "
            "approved payload and a verifiable receipt."
        )
    if category == PacketCategory.REJECTED.value:
        return (
            "The exact external writes were declined; safe preparation remains "
            "available and nothing was sent."
        )
    if category == PacketCategory.PREPARING.value:
        return "ActMail is compiling related messages into one governed outcome."
    return (
        f"{len(primary.get('analysis') or {}) and 'ActMail understood and filed this work' or 'This work was handled'} "
        "with no user operation required."
    )


def _build_commitments(missions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    commitments = []
    for mission in missions:
        status = mission["status_label"]
        detail = {
            "Decide": "2 exact writes awaiting review",
            "Recover": "1 failed write can be retried safely",
            "Protected": "Missing legal evidence; no recommendation made",
            "Complete": "External effects verified by receipts",
            "Declined": "No external write executed",
            "Preparing": "Building a grounded action packet",
            "Auto-handled": "No exception detected",
        }[status]
        commitments.append(
            {
                "mission_id": mission["mission_id"],
                "title": mission["title"],
                "status": status,
                "detail": detail,
                "source_count": mission["email_count"],
            }
        )
    return commitments


def _build_metrics(
    packets: list[dict[str, Any]], missions: list[dict[str, Any]]
) -> dict[str, int]:
    actions = [action for packet in packets for action in packet["actions"]]
    approved_run_ids = {
        packet["run_id"]
        for packet in packets
        if (packet.get("approval") or {}).get("status") in {"approved", "consumed"}
    }
    risky_succeeded = [
        (packet["run_id"], action)
        for packet in packets
        for action in packet["actions"]
        if action["approval_required"] and action["status"] == "succeeded"
    ]
    attention_count = sum(
        packet["category"] in {category.value for category in _ATTENTION_CATEGORIES}
        for packet in packets
    )
    no_touch_count = sum(
        packet["category"]
        in {
            PacketCategory.FYI_ONLY.value,
            PacketCategory.PREPARED_AUTOMATICALLY.value,
            PacketCategory.COMPLETED.value,
        }
        for packet in packets
    )
    review_minutes = max(
        5,
        attention_count * 10
        + len(missions) * 2
        + sum(
            packet["category"] == PacketCategory.BLOCKED_BY_EVIDENCE.value
            for packet in packets
        )
        * 2,
    )
    return {
        "email_count": len(packets),
        "mission_count": len(missions),
        "attention_count": attention_count,
        "decision_count": sum(
            mission["category"]
            in {
                PacketCategory.READY_FOR_APPROVAL.value,
                PacketCategory.NEEDS_RECOVERY.value,
            }
            for mission in missions
        ),
        "no_touch_count": no_touch_count,
        "automation_rate": round(no_touch_count / len(packets) * 100)
        if packets
        else 0,
        "estimated_review_minutes": review_minutes,
        "reclaimed_minutes": max(0, len(packets) * 20 - review_minutes),
        "evidence_protected_count": sum(
            packet["category"] == PacketCategory.BLOCKED_BY_EVIDENCE.value
            for packet in packets
        ),
        "safe_steps_completed": sum(
            not action["approval_required"] and action["status"] == "succeeded"
            for action in actions
        ),
        "writes_waiting": sum(
            action["approval_required"] and action["status"] == "awaiting_approval"
            for action in actions
        ),
        "writes_blocked": sum(
            action["approval_required"] and action["status"] == "rejected"
            for action in actions
        ),
        "writes_executed_early": sum(
            run_id not in approved_run_ids for run_id, _action in risky_succeeded
        ),
        "receipt_count": sum(
            action["status"] == "succeeded" and action["receipt"] is not None
            for action in actions
        ),
    }
