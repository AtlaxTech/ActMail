"""Embedding providers (TECH_DESIGN §10.2).

FakeEmbedding = deterministic hash-based embedding for offline tests.
LiveEmbedding (future) = real embeddings API. Both implement
EmbeddingProvider so retrieval code is provider-agnostic — same pattern
as ModelProvider in module 2 (spec is not the implementation).
"""
from __future__ import annotations

import hashlib
from typing import Protocol

import numpy as np

EMBED_DIM = 64


class EmbeddingProvider(Protocol):
    """Spec for embedding providers (the spec is not the implementation)."""

    @property
    def name(self) -> str: ...

    @property
    def dim(self) -> int: ...

    def embed(self, text: str) -> np.ndarray: ...


class FakeEmbedding:
    """Deterministic hash embedding (offline, reproducible).

    Same text → same vector, always. Tokens are hashed to dimensions so
    overlapping words produce overlapping dimensions — this gives Hit@3
    a fighting chance instead of pure noise. L2-normalized so cosine
    similarity reduces to a dot product.
    """

    name = "fake-embedding-v1"
    dim = EMBED_DIM

    def embed(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dim, dtype=np.float32)
        for token in text.lower().split():
            h = int(hashlib.md5(token.encode()).hexdigest(), 16)
            vec[h % self.dim] += 1.0
        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm
        return vec
