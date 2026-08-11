"""Knowledge store: LanceDB ingestion + retrieval (TECH_DESIGN §10).

Ingestion: read markdown from data/knowledge/, split by section, embed
each chunk, store in LanceDB. content_hash dedup skips re-embedding
unchanged chunks (matters for live embeddings; FakeEmbedding is cheap
but the dedup contract is the same).

Retrieval: embed query, cosine top-5, threshold filter, cap at 3 hits.

This is an adapter — it imports LanceDB, but returns domain ContextHit
so the workflow never touches LanceDB directly.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import lancedb

from app.domain.context import ContextHit
from app.domain.enums import SourceType
from .embeddings import EmbeddingProvider

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "data" / "knowledge"
DEFAULT_TABLE = "knowledge_chunks"
DEFAULT_THRESHOLD = 0.05
DEFAULT_TOP_K = 5
MAX_HITS = 3


def _content_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _split_markdown(text: str) -> list[tuple[str, str]]:
    """Split markdown by '## ' headers. Returns (section, text) pairs.

    The intro (everything before the first ##) becomes one chunk keyed
    by the # title. Each ## section becomes its own chunk. These small
    demo docs naturally land in the 300-500 token target.
    """
    chunks: list[tuple[str, str]] = []
    parts = re.split(r"^##\s+", text, flags=re.MULTILINE)
    if parts[0].strip():
        first_line = parts[0].strip().splitlines()[0]
        title = first_line.lstrip("# ").strip() or "intro"
        chunks.append((title, parts[0].strip()))
    for part in parts[1:]:
        if not part.strip():
            continue
        header = part.splitlines()[0].strip()
        chunks.append((header, f"## {part.strip()}"))
    return chunks


class KnowledgeStore:
    """LanceDB-backed knowledge store.

    The store is the ONLY thing that touches LanceDB; it returns
    ContextHit so callers stay provider-agnostic (same pattern as
    ModelGateway in module 2).
    """

    def __init__(
        self,
        embedder: EmbeddingProvider,
        db_uri: str = "~/.actmail/lancedb",
        table_name: str = DEFAULT_TABLE,
    ) -> None:
        self._embedder = embedder
        self._db_uri = str(Path(db_uri).expanduser())
        self._table_name = table_name
        self._db = lancedb.connect(self._db_uri)

    def ingest_dir(
        self, dir_path: Path = KNOWLEDGE_DIR
    ) -> tuple[int, int]:
        """Ingest all .md files. Returns (new_count, skipped_count).

        content_hash dedup: chunks whose hash already exists in the
        table are skipped (no re-embedding). This is the dedup contract
        from TECH_DESIGN §10.1 — it matters for live embeddings; we
        honor it with FakeEmbedding too so tests prove the behavior.
        """
        existing_hashes = self._existing_hashes()
        records: list[dict] = []
        skipped = 0
        for md_path in sorted(dir_path.glob("*.md")):
            text = md_path.read_text(encoding="utf-8")
            doc_id = md_path.stem
            for section, chunk_text in _split_markdown(text):
                ch = _content_hash(chunk_text)
                if ch in existing_hashes:
                    skipped += 1
                    continue
                chunk_id = f"{doc_id}::{section}"
                records.append({
                    "chunk_id": chunk_id,
                    "doc_id": doc_id,
                    "title": doc_id.replace("_", " ").title(),
                    "section": section,
                    "source_path": str(md_path),
                    "text": chunk_text,
                    "content_hash": ch,
                    "vector": self._embedder.embed(chunk_text).tolist(),
                })
        if records:
            if self._table_name in self._db.table_names():
                self._db.open_table(self._table_name).add(records)
            else:
                self._db.create_table(self._table_name, records)
        return len(records), skipped

    def _existing_hashes(self) -> set[str]:
        if self._table_name not in self._db.table_names():
            return set()
        tbl = self._db.open_table(self._table_name)
        arrow_tbl = tbl.to_arrow()
        return set(arrow_tbl["content_hash"].to_pylist())

    def retrieve(
        self,
        query: str,
        top_k: int = DEFAULT_TOP_K,
        threshold: float = DEFAULT_THRESHOLD,
        max_hits: int = MAX_HITS,
    ) -> list[ContextHit]:
        """Retrieve chunks: cosine top-k → threshold filter → cap at max_hits."""
        if self._table_name not in self._db.table_names():
            return []
        tbl = self._db.open_table(self._table_name)
        qvec = self._embedder.embed(query).tolist()
        rows = tbl.search(qvec).metric("cosine").limit(top_k).to_list()
        hits: list[ContextHit] = []
        for row in rows:
            # cosine distance: 0 = identical, 1 = orthogonal
            sim = max(0.0, 1.0 - float(row["_distance"]))
            if sim < threshold:
                continue
            hits.append(ContextHit(
                source_id=row["chunk_id"],
                source_type=SourceType.KNOWLEDGE,
                title=row["title"],
                snippet=row["text"],
                score=round(sim, 4),
                metadata={
                    "doc_id": row["doc_id"],
                    "section": row["section"],
                    "source_path": row["source_path"],
                },
            ))
            if len(hits) >= max_hits:
                break
        return hits
