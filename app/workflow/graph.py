"""LangGraph state machine (TECH_DESIGN §6).

Explicit nodes + conditional edges. Why LangGraph over an open ReAct agent
or a hand-rolled FSM (TECH_DESIGN §4 "不做开放式工具循环", §3.3):

- Explicit control flow is auditable and resumable (checkpoint). An open
  tool-calling loop hides control flow inside the model, making it hard to
  verify, gate, or resume after a crash.
- Planner-executor with a guard is easier to verify than autonomous loops:
  the model proposes a plan; deterministic code guards, authorizes, and
  executes. The model never claims a tool ran.
- LangGraph gives checkpoint + interrupt/resume for free (module 5 uses
  interrupt for approval); a hand-rolled FSM would need to re-build that.

Module 4 builds the safe-execution path (load -> analyze -> retrieve ->
build_plan -> guard -> execute_safe -> verify -> persist -> finalize).
Module 5 inserts permission_gate + awaiting_approval + execute_approved
for HIGH-risk actions between execute_safe and verify.
"""
from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.workflow.nodes import (
    analyze_email_node,
    build_plan_node,
    execute_safe_node,
    finalize_node,
    guard_plan_node,
    load_email_node,
    persist_confirmed_memory_node,
    retrieve_context_node,
    verify_node,
)
from app.workflow.state import RunState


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


def build_graph(
    *,
    email_loader,
    gateway,
    knowledge_store,
    memory_store,
):
    """Compile the ActMail workflow graph.

    All dependencies are injected so tests pass fakes and the graph stays
    deterministic + offline (NFR-2).
    """
    g = StateGraph(RunState)
    g.add_node("load_email", load_email_node(email_loader))
    g.add_node("analyze_email", analyze_email_node(gateway))
    g.add_node("retrieve_context", retrieve_context_node(knowledge_store, memory_store))
    g.add_node("build_plan", build_plan_node(gateway))
    g.add_node("guard_plan", guard_plan_node())
    g.add_node("execute_safe", execute_safe_node())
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
    g.add_edge("execute_safe", "verify")
    g.add_edge("verify", "persist_confirmed_memory")
    g.add_edge("persist_confirmed_memory", "finalize")
    g.add_edge("finalize", END)

    return g.compile(checkpointer=MemorySaver())
