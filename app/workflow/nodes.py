"""LangGraph nodes (TECH_DESIGN §6).

Each node is a function (state) -> partial state update. Dependencies
(gateway, stores) are injected via closure factories so nodes stay testable
and deterministic code owns all side effects. The model only PROPOSES (via
gateway); these nodes validate, route, execute, and verify — never let the
model claim a tool ran.
"""
from __future__ import annotations

from app.domain.approval import ApprovalDecision
from app.domain.context import ContextHit
from app.domain.enums import (
    ActionStatus,
    ApprovalDecisionValue,
    RunStatus,
    SourceType,
)
from app.retrieval.guard import check_evidence_refs
from langgraph.types import interrupt


def load_email_node(email_loader):
    def node(state):
        email = email_loader(state["email_id"])
        return {"email": email, "status": RunStatus.ANALYZING}
    return node


def analyze_email_node(gateway):
    def node(state):
        result = gateway.analyze_email(state["email"])
        usage = state["usage"]
        usage.add(result.usage.input_tokens, result.usage.output_tokens)
        return {"analysis": result.analysis, "usage": usage, "status": RunStatus.RETRIEVING}
    return node


def retrieve_context_node(knowledge_store, memory_store):
    def node(state):
        analysis = state["analysis"]
        query = analysis.retrieval_query or ""
        # Confirmed user preferences are deterministic facts, not fuzzy search
        # guesses.  Put them first, then append bounded knowledge retrieval.
        # The evidence guard still treats both as an explicit allowlist.
        memory_hits = [
            ContextHit(
                source_id=memory.memory_id,
                source_type=SourceType.USER_MEMORY,
                title="Confirmed preference",
                snippet=memory.content,
                score=1.0,
                metadata={"confirmed_at": memory.confirmed_at},
            )
            for memory in memory_store.list_for_user(state["user_id"])
        ]
        knowledge_hits = knowledge_store.retrieve(query) if query.strip() else []
        hits = memory_hits + knowledge_hits
        return {"context_hits": hits, "status": RunStatus.PLANNING}
    return node


def build_plan_node(gateway):
    def node(state):
        result = gateway.build_plan(
            state["email"], state["analysis"], state["context_hits"]
        )
        usage = state["usage"]
        usage.add(result.usage.input_tokens, result.usage.output_tokens)
        return {"plan": result.plan, "usage": usage}
    return node


def guard_plan_node():
    """Evidence allowlist guard (TECH_DESIGN §10.2 step 6).

    This is the second boundary after the schema boundary: the plan's
    evidence_refs must all be in the retrieved allowlist. A fabricated ref
    -> REJECTED, plan never reaches execute_safe.
    """
    def node(state):
        plan = state["plan"]
        if plan is None:
            return {"plan_denied_reason": "no plan produced", "status": RunStatus.REJECTED}
        guard_result = check_evidence_refs(plan.evidence_refs, state["context_hits"])
        if not guard_result.ok:
            reason = (
                f"evidence refs not in retrieved context: {guard_result.violated_refs}"
            )
            return {"plan_denied_reason": reason, "status": RunStatus.REJECTED}
        return {"plan_denied_reason": None, "status": RunStatus.EXECUTING_SAFE}
    return node


def execute_safe_node(registry):
    def node(state):
        plan = state["plan"]
        results = [
            registry.execute(state["run_id"], action)
            for action in plan.actions
            if not registry.requires_approval(action.tool_args.tool)
        ]
        return {"action_results": results}
    return node


def permission_gate_node(policy, approval_repository, registry):
    """Persist the exact risky payload before entering the interrupt node."""
    def node(state):
        request = policy.build_request(state["run_id"], state["plan"])
        if request is None:
            return {"pending_approval": None, "status": RunStatus.VERIFYING}
        request = approval_repository.save_pending(request)
        results = list(state.get("action_results", []))
        existing = {result.action_id for result in results}
        for action in policy.risky_actions(state["plan"]):
            awaiting = registry.awaiting_result(state["run_id"], action)
            if awaiting.action_id not in existing:
                results.append(awaiting)
        return {
            "pending_approval": request,
            "action_results": sorted(results, key=lambda result: result.ordinal),
            "status": RunStatus.AWAITING_APPROVAL,
        }
    return node


def await_approval_node(policy, approval_repository):
    """Pure pause point: no external tool runs before interrupt()."""
    def node(state):
        request = state["pending_approval"]
        raw_decision = interrupt(request.model_dump(mode="json"))
        decision = ApprovalDecision.model_validate(raw_decision)
        policy.validate(request, decision)
        stored = approval_repository.record_decision(decision)
        return {
            "approval_decision": decision,
            "pending_approval": stored,
            "status": (
                RunStatus.EXECUTING_APPROVED
                if decision.decision == ApprovalDecisionValue.APPROVE
                else RunStatus.REJECTED
            ),
        }
    return node


def execute_approved_node(policy, approval_repository, registry):
    def node(state):
        request = state["pending_approval"]
        decision = state["approval_decision"]
        if decision is None:
            raise RuntimeError("approved execution requires an approval decision")
        # The stored request is APPROVED now; validate exact identity manually
        # before the first high-risk executor is called.
        if (
            decision.approval_id != request.approval_id
            or decision.run_id != request.run_id
            or decision.payload_hash != request.payload_hash
            or decision.decision != ApprovalDecisionValue.APPROVE
        ):
            raise RuntimeError("approved execution does not match pending payload")
        replacements = {
            registry.awaiting_result(state["run_id"], action).action_id:
                registry.execute(state["run_id"], action)
            for action in policy.risky_actions(state["plan"])
        }
        results = [
            replacements.get(result.action_id, result)
            for result in state.get("action_results", [])
        ]
        all_approved_succeeded = all(
            result.status == ActionStatus.SUCCEEDED
            for result in results
            if result.action_id in replacements
        )
        stored_request = (
            approval_repository.mark_consumed(request.approval_id)
            if all_approved_succeeded
            else request
        )
        return {
            "action_results": sorted(results, key=lambda result: result.ordinal),
            "pending_approval": stored_request,
            "status": RunStatus.VERIFYING,
        }
    return node


def reject_actions_node():
    def node(state):
        results = [
            result.model_copy(update={"status": ActionStatus.REJECTED})
            if result.status == ActionStatus.AWAITING_APPROVAL
            else result
            for result in state.get("action_results", [])
        ]
        return {"action_results": results, "status": RunStatus.REJECTED}
    return node


def verify_node():
    def node(state):
        results = state.get("action_results", [])
        any_failed = any(r.status.value == "failed" for r in results)
        any_succeeded = any(r.status.value == "succeeded" for r in results)
        any_rejected = any(r.status.value == "rejected" for r in results)
        if any_rejected:
            status = RunStatus.REJECTED
        elif any_failed and any_succeeded:
            status = RunStatus.PARTIAL
        elif any_failed:
            status = RunStatus.FAILED
        else:
            status = RunStatus.SUCCEEDED
        return {"status": status}
    return node


def persist_confirmed_memory_node(memory_store):
    """Pass-through in module 4 (TECH_DESIGN §9.2).

    Automatic memory extraction from email is a later module. Here we only
    surface already-confirmed memory so finalize can include it.
    """
    def node(state):
        return {"confirmed_memory": memory_store.list_for_user(state["user_id"])}
    return node


def finalize_node():
    def node(state):
        status = state["status"]
        terminal = {RunStatus.SUCCEEDED, RunStatus.PARTIAL, RunStatus.FAILED, RunStatus.REJECTED}
        if status not in terminal:
            status = RunStatus.REJECTED if state.get("plan_denied_reason") else RunStatus.SUCCEEDED
        return {"status": status}
    return node
