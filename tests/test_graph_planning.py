"""Module 4 — Graph & Planning tests (TECH_DESIGN §6; Playbook module 4).

Stop evidence:
- Newsletter forms NO action plan (不写) -> finalize with empty actions.
- Project Alpha forms an ORDERED plan -> execute_safe runs safe actions.
- Fabricated evidence_ref -> guard_plan rejects, plan never executes.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.domain.email import Email
from app.domain.enums import RunStatus
from app.domain.run import UsageSummary
from app.model.base import ModelCallResult, ModelUsage
from app.model.fake import FakeModel
from app.model.gateway import ModelGateway
from app.retrieval.embeddings import FakeEmbedding
from app.retrieval.knowledge import KnowledgeStore
from app.retrieval.memory import MemoryStore
from app.workflow.graph import build_graph


# ---- fixtures ----

def _load_emails() -> dict[str, Email]:
    path = Path(__file__).resolve().parent.parent / "data" / "fixtures" / "emails.json"
    data = json.loads(path.read_text())
    return {e["id"]: Email(**e) for e in data["emails"]}


_EMAILS = _load_emails()


@pytest.fixture()
def store(tmp_path):
    s = KnowledgeStore(
        embedder=FakeEmbedding(),
        db_uri=str(tmp_path / "lancedb"),
        table_name="test_chunks",
    )
    s.ingest_dir()
    return s


@pytest.fixture()
def graph(store):
    return build_graph(
        email_loader=lambda eid: _EMAILS[eid],
        gateway=ModelGateway(FakeModel()),
        knowledge_store=store,
        memory_store=MemoryStore(),
    )


def _initial_state(email_id: str) -> dict:
    return {
        "run_id": "run-test",
        "thread_id": "thread-test",
        "user_id": "user-test",
        "email_id": email_id,
        "email": None,
        "analysis": None,
        "context_hits": [],
        "plan": None,
        "plan_denied_reason": None,
        "action_results": [],
        "confirmed_memory": [],
        "errors": [],
        "status": RunStatus.CREATED,
        "usage": UsageSummary(),
    }


CONFIG = {"configurable": {"thread_id": "thread-test"}}


# ---- stop evidence 1: Newsletter writes nothing ----

class TestNewsletterNoAction:
    def test_newsletter_forms_no_actions(self, graph):
        result = graph.invoke(_initial_state("email-newsletter"), config=CONFIG)
        assert result["plan"] is not None
        assert result["plan"].actions == []
        assert result["action_results"] == []
        assert result["status"] == RunStatus.SUCCEEDED
        assert result["plan_denied_reason"] is None


# ---- stop evidence 2: Project Alpha forms ordered plan ----

class TestAlphaOrderedPlan:
    def test_alpha_forms_plan_with_actions(self, graph):
        result = graph.invoke(_initial_state("email-alpha-review"), config=CONFIG)
        plan = result["plan"]
        assert plan is not None
        assert len(plan.actions) >= 2
        # actions are ordered by ordinal
        ordinals = [a.ordinal for a in plan.actions]
        assert ordinals == sorted(ordinals)
        # safe actions executed (calendar.find_slots + mail.save_draft are LOW)
        results = result["action_results"]
        assert len(results) == len(plan.actions)
        assert any(r.status.value == "succeeded" for r in results)
        # Module 5 extends the Alpha plan with two HIGH-risk actions.  Safe
        # actions still run first; the graph then pauses before those writes.
        assert result["status"] == RunStatus.AWAITING_APPROVAL
        assert any(r.status.value == "awaiting_approval" for r in results)

    def test_alpha_plan_evidence_refs_are_real(self, graph):
        """The plan's evidence_refs must all come from retrieved context."""
        result = graph.invoke(_initial_state("email-alpha-review"), config=CONFIG)
        allowed = {h.source_id for h in result["context_hits"]}
        for ref in result["plan"].evidence_refs:
            assert ref.source_id in allowed


# ---- stop evidence 3: fabricated ref rejected by guard ----

class _FakeRefProvider:
    """Provider double that emits a fabricated evidence_ref.

    Same as FakeModel but build_plan injects a source_id that was never
    retrieved — to exercise guard_plan's reject path.
    """
    name = "fake-ref-model"
    _inner = FakeModel()

    def analyze_email(self, email, prompt_version, *, repair_context=None):
        return self._inner.analyze_email(email, prompt_version, repair_context=repair_context)

    def build_plan(self, email, analysis, context, prompt_version, *, repair_context=None):
        call = self._inner.build_plan(email, analysis, context, prompt_version, repair_context=repair_context)
        raw = call.raw_output
        # Inject a fabricated ref the guard must reject.
        raw["evidence_refs"] = [
            {
                "source_id": "FAKED::never_retrieved",
                "source_type": "knowledge",
                "snippet": "this source does not exist in context",
            }
        ]
        return ModelCallResult(raw_output=raw, usage=call.usage, model=self.name)


class TestGuardRejectsFabricatedRef:
    def test_fabricated_ref_rejected(self, store):
        g = build_graph(
            email_loader=lambda eid: _EMAILS[eid],
            gateway=ModelGateway(_FakeRefProvider()),
            knowledge_store=store,
            memory_store=MemoryStore(),
        )
        result = g.invoke(_initial_state("email-alpha-review"), config=CONFIG)
        assert result["status"] == RunStatus.REJECTED
        assert result["plan_denied_reason"] is not None
        assert "FAKED::never_retrieved" in result["plan_denied_reason"]
        # Crucially: no action executed despite the plan having actions.
        assert result["action_results"] == []


# ---- build_plan gateway: shape boundary (module 2 pattern reused) ----

class TestBuildPlanGateway:
    def test_build_plan_returns_validated_plan(self):
        gw = ModelGateway(FakeModel())
        email = _EMAILS["email-alpha-review"]
        # analyze first (build_plan needs analysis + context)
        analysis = gw.analyze_email(email).analysis
        result = gw.build_plan(email, analysis, context=[])
        assert result.prompt_version == "build_plan:v1"
        assert result.repair_attempts == 0
        assert result.plan.goal
        assert len(result.plan.actions) >= 2

    def test_build_plan_usage_accounted(self):
        gw = ModelGateway(FakeModel())
        email = _EMAILS["email-alpha-review"]
        analysis = gw.analyze_email(email).analysis
        result = gw.build_plan(email, analysis, context=[])
        assert result.usage.input_tokens > 0
        assert result.usage.output_tokens > 0
