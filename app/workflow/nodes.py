"""LangGraph nodes (TECH_DESIGN §6).

Each node is a function (state) -> partial state update. Dependencies
(gateway, stores) are injected via closure factories so nodes stay testable
and deterministic code owns all side effects. The model only PROPOSES (via
gateway); these nodes validate, route, execute, and verify — never let the
model claim a tool ran.
"""
from __future__ import annotations

from app.domain.enums import RunStatus
from app.retrieval.guard import check_evidence_refs
from app.workflow.tools import execute_safe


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
        hits = knowledge_store.retrieve(query) if query.strip() else []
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


def execute_safe_node():
    def node(state):
        plan = state["plan"]
        results = [execute_safe(action) for action in plan.actions]
        return {"action_results": results, "status": RunStatus.VERIFYING}
    return node


def verify_node():
    def node(state):
        results = state.get("action_results", [])
        any_failed = any(r.status.value == "failed" for r in results)
        any_succeeded = any(r.status.value == "succeeded" for r in results)
        if any_failed and any_succeeded:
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
