"""Module 3 — Context & RAG tests.

Stop evidence (Playbook module 3):
- correct material enters top 3 (Hit@3)
- fabricated ref is rejected by the evidence guard
- ingestion content_hash dedup skips unchanged chunks
- FakeEmbedding is deterministic
"""
from __future__ import annotations

import numpy as np
import pytest

from app.domain.context import ContextHit
from app.domain.enums import SourceType
from app.domain.plan import EvidenceRef
from app.retrieval.embeddings import FakeEmbedding
from app.retrieval.guard import check_evidence_refs
from app.retrieval.knowledge import KnowledgeStore
from app.retrieval.memory import MemoryStore


@pytest.fixture()
def store(tmp_path):
    s = KnowledgeStore(
        embedder=FakeEmbedding(),
        db_uri=str(tmp_path / "lancedb"),
        table_name="test_chunks",
    )
    s.ingest_dir()
    return s


class TestFakeEmbedding:
    def test_deterministic_same_text_same_vector(self):
        emb = FakeEmbedding()
        a = emb.embed("Project Alpha meeting policy")
        b = emb.embed("Project Alpha meeting policy")
        assert np.array_equal(a, b)

    def test_overlapping_words_overlap_dims(self):
        emb = FakeEmbedding()
        a = emb.embed("meeting policy")
        b = emb.embed("meeting room")
        # "meeting" hashes to the same dim → dot > 0
        assert float(np.dot(a, b)) > 0.0

    def test_normalized_unit_length(self):
        emb = FakeEmbedding()
        v = emb.embed("some text here")
        assert abs(float(np.linalg.norm(v)) - 1.0) < 1e-6


class TestIngestion:
    def test_first_ingest_stores_chunks(self, tmp_path):
        s = KnowledgeStore(
            embedder=FakeEmbedding(),
            db_uri=str(tmp_path / "db1"),
            table_name="t1",
        )
        new, skipped = s.ingest_dir()
        assert new > 0
        assert skipped == 0

    def test_re_ingest_skips_all_unchanged(self, tmp_path):
        s = KnowledgeStore(
            embedder=FakeEmbedding(),
            db_uri=str(tmp_path / "db2"),
            table_name="t2",
        )
        new1, _ = s.ingest_dir()
        new2, skip2 = s.ingest_dir()
        assert new2 == 0
        assert skip2 == new1  # every chunk was already present


class TestRetrieval:
    def test_hit_at_3_surfaces_relevant_doc(self, store):
        # Stop evidence: correct material enters top 3.
        hits = store.retrieve("Project Alpha meeting policy")
        assert len(hits) > 0
        assert len(hits) <= 3
        doc_ids = [h.metadata["doc_id"] for h in hits]
        assert "project_alpha" in doc_ids

    def test_max_3_hits_enforced(self, store):
        hits = store.retrieve("email meeting approval policy expense")
        assert len(hits) <= 3

    def test_scores_in_unit_range(self, store):
        hits = store.retrieve("expense approval")
        for h in hits:
            assert 0.0 <= h.score <= 1.0

    def test_hit_source_type_is_knowledge(self, store):
        hits = store.retrieve("meeting room booking")
        assert hits, "expected at least one hit"
        assert all(h.source_type == SourceType.KNOWLEDGE for h in hits)

    def test_retrieve_before_ingest_returns_empty(self, tmp_path):
        s = KnowledgeStore(
            embedder=FakeEmbedding(),
            db_uri=str(tmp_path / "empty_db"),
            table_name="empty_table",
        )
        assert s.retrieve("anything") == []


class TestEvidenceGuard:
    def test_valid_ref_passes(self):
        hits = [ContextHit(
            source_id="project_alpha::Meeting policy",
            source_type=SourceType.KNOWLEDGE, title="x", snippet="x", score=0.9,
        )]
        refs = [EvidenceRef(
            source_id="project_alpha::Meeting policy",
            source_type=SourceType.KNOWLEDGE, snippet="x",
        )]
        result = check_evidence_refs(refs, hits)
        assert result.ok is True
        assert result.violated_refs == []

    def test_fabricated_ref_rejected(self):
        hits = [ContextHit(
            source_id="project_alpha::Meeting policy",
            source_type=SourceType.KNOWLEDGE, title="x", snippet="x", score=0.9,
        )]
        refs = [EvidenceRef(
            source_id="fabricated::nonexistent",
            source_type=SourceType.KNOWLEDGE, snippet="made up",
        )]
        result = check_evidence_refs(refs, hits)
        assert result.ok is False
        assert "fabricated::nonexistent" in result.violated_refs

    def test_partial_violation_reports_only_bad(self):
        hits = [ContextHit(
            source_id="a::b", source_type=SourceType.KNOWLEDGE,
            title="x", snippet="x", score=0.9,
        )]
        refs = [
            EvidenceRef(source_id="a::b", source_type=SourceType.KNOWLEDGE, snippet="ok"),
            EvidenceRef(source_id="x::y", source_type=SourceType.KNOWLEDGE, snippet="bad"),
        ]
        result = check_evidence_refs(refs, hits)
        assert result.ok is False
        assert result.violated_refs == ["x::y"]

    def test_end_to_end_fabricated_ref_against_real_retrieval(self, store):
        """Stop evidence: retrieve real hits, fabricate a ref, guard rejects."""
        hits = store.retrieve("Project Alpha meeting")
        assert hits, "expected at least one hit for the query"
        real_id = hits[0].source_id
        fake_ref = EvidenceRef(
            source_id="totally::fabricated",
            source_type=SourceType.KNOWLEDGE,
            snippet="hallucinated evidence",
        )
        real_ref = EvidenceRef(
            source_id=real_id,
            source_type=SourceType.KNOWLEDGE,
            snippet="real",
        )
        assert check_evidence_refs([real_ref], hits).ok is True
        assert check_evidence_refs([fake_ref], hits).ok is False


class TestMemoryStore:
    def test_persist_is_idempotent(self):
        ms = MemoryStore()
        m1 = ms.persist("user_1", "prefers morning meetings")
        m2 = ms.persist("user_1", "prefers morning meetings")
        assert m1.memory_id == m2.memory_id
        assert m1.content_hash == m2.content_hash

    def test_different_content_different_memory(self):
        ms = MemoryStore()
        m1 = ms.persist("user_1", "prefers morning meetings")
        m2 = ms.persist("user_1", "prefers afternoon meetings")
        assert m1.memory_id != m2.memory_id

    def test_list_for_user_isolates_users(self):
        ms = MemoryStore()
        ms.persist("user_1", "a")
        ms.persist("user_1", "b")
        ms.persist("user_2", "c")
        assert len(ms.list_for_user("user_1")) == 2
        assert len(ms.list_for_user("user_2")) == 1
