"""LangGraph state machine (TECH_DESIGN §6).

Explicit nodes + conditional edges. Why LangGraph over an open ReAct agent
or a hand-rolled FSM (TECH_DESIGN §4 "不做开放式工具循环", §3.3):

- Explicit control flow is auditable and resumable (checkpoint). An open
  tool-calling loop hides control flow inside the model, making it hard to
  verify, gate, or resume after a crash.
- Planner-executor with a guard is easier to verify than autonomous loops:
  the model proposes a plan; deterministic code guards, authorizes, and
  executes. The model never claims a tool ran.
- LangGraph supplies checkpoint + interrupt/resume primitives; Module 5 wires
  them to ActMail's exact-payload approval policy.  A hand-rolled FSM would
  need equivalent persistence and resume semantics.

The current graph runs safe actions first, persists an ApprovalRequest for
HIGH-risk actions, pauses in a side-effect-free await node, and then routes a
validated resume decision to execute_approved or reject_actions.
"""
from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.workflow.nodes import (
    analyze_email_node,
    await_approval_node,
    build_plan_node,
    execute_approved_node,
    execute_safe_node,
    finalize_node,
    guard_plan_node,
    load_email_node,
    permission_gate_node,
    persist_confirmed_memory_node,
    reject_actions_node,
    retrieve_context_node,
    verify_node,
)
from app.workflow.state import RunState
from app.workflow.serialization import checkpoint_serializer


def _route_after_guard(state) -> str:
    """Conditional edge: guard_plan -> finalize or execute_safe.

    finalize when: plan denied, no plan, or plan has no actions (e.g.
    newsletter — "不写"). execute_safe when: plan has actions to run.
    """
    plan = state.get("plan")
    denied = state.get("plan_denied_reason")
    if denied or plan is None or not plan.actions:
        return "finalize"
    return "execute_safe"


def _route_after_permission(state) -> str:
    return "await_approval" if state.get("pending_approval") else "verify"


def _route_after_decision(state) -> str:
    decision = state.get("approval_decision")
    if decision is not None and decision.decision.value == "approve":
        return "execute_approved"
    return "reject_actions"


def build_graph(
    *,
    email_loader,
    gateway,
    knowledge_store,
    memory_store,
    registry=None,
    permission_policy=None,
    approval_repository=None,
    checkpointer=None,
):
    """Compile the ActMail workflow graph.

    All dependencies are injected so tests pass fakes and the graph stays
    deterministic + offline (NFR-2).
    """
    if registry is None:
        from app.tools.registry import ToolRegistry
        registry = ToolRegistry()
    if permission_policy is None:
        from app.workflow.permission import PermissionPolicy
        permission_policy = PermissionPolicy(registry)
    if approval_repository is None:
        from app.persistence.approval import ApprovalRepository
        approval_repository = ApprovalRepository(":memory:")
    if checkpointer is None:
        checkpointer = MemorySaver(serde=checkpoint_serializer())

    g = StateGraph(RunState)
    g.add_node("load_email", load_email_node(email_loader))
    g.add_node("analyze_email", analyze_email_node(gateway))
    g.add_node("retrieve_context", retrieve_context_node(knowledge_store, memory_store))
    g.add_node("build_plan", build_plan_node(gateway))
    g.add_node("guard_plan", guard_plan_node())
    g.add_node("execute_safe", execute_safe_node(registry))
    g.add_node(
        "permission_gate",
        permission_gate_node(permission_policy, approval_repository, registry),
    )
    g.add_node(
        "await_approval",
        await_approval_node(permission_policy, approval_repository),
    )
    g.add_node(
        "execute_approved",
        execute_approved_node(permission_policy, approval_repository, registry),
    )
    g.add_node("reject_actions", reject_actions_node())
    g.add_node("verify", verify_node())
    g.add_node("persist_confirmed_memory", persist_confirmed_memory_node(memory_store))
    g.add_node("finalize", finalize_node())

    g.add_edge(START, "load_email")
    g.add_edge("load_email", "analyze_email")
    g.add_edge("analyze_email", "retrieve_context")
    g.add_edge("retrieve_context", "build_plan")
    g.add_edge("build_plan", "guard_plan")
    g.add_conditional_edges(
        "guard_plan",
        _route_after_guard,
        {"finalize": "finalize", "execute_safe": "execute_safe"},
    )
    g.add_edge("execute_safe", "permission_gate")
    g.add_conditional_edges(
        "permission_gate",
        _route_after_permission,
        {"await_approval": "await_approval", "verify": "verify"},
    )
    g.add_conditional_edges(
        "await_approval",
        _route_after_decision,
        {"execute_approved": "execute_approved", "reject_actions": "reject_actions"},
    )
    g.add_edge("execute_approved", "verify")
    g.add_edge("reject_actions", "verify")
    g.add_edge("verify", "persist_confirmed_memory")
    g.add_edge("persist_confirmed_memory", "finalize")
    g.add_edge("finalize", END)

    return g.compile(checkpointer=checkpointer)
