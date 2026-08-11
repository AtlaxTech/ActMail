"""Retrieval subsystem: embeddings, knowledge store, memory, evidence guard.

This package is an ADAPTER layer (TECH_DESIGN §4) — it may import LanceDB
and the embedding provider, but domain may not import it. Retrieval
returns domain types (ContextHit, MemoryCandidate) so the workflow never
touches LanceDB directly.
"""
