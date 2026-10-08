"""Hybrid Retrieval Engine: Vector Semantic Search + PostgreSQL Full-Text Search.

Architecture & High-Availability Design:
----------------------------------------
1. Hybrid Architecture:
   - Priority 1 (Semantic): Vector search queries Pinecone for semantic similarity using embeddings.
   - Priority 2 (Lexical Fallback): PostgreSQL full-text search (`ts_rank_cd` over indexed chunks)
     runs under RLS. If vector search encounters timeouts or rate limits, lexical search ensures
     the assistant never fails or goes blank.
2. Result Deduplication & Provenance:
   - Results are unified into `Passage` objects tagged with their origin (`vector` vs `lexical`)
     and deduplicated by `chunk_id`.
   - `as_context(passages)` formats chunks into numbered citations for the prompt.
"""

from __future__ import annotations

from app.services.retrieval import (
    MIN_RANK,
    MIN_VECTOR_SCORE,
    TOP_K,
    Passage,
    as_context,
    search,
)

# Ergonomic aliases for developer convenience
RetrievedChunk = Passage
retrieve_relevant_chunks = search
hybrid_search = search

__all__ = [
    "MIN_RANK",
    "MIN_VECTOR_SCORE",
    "TOP_K",
    "Passage",
    "RetrievedChunk",
    "as_context",
    "hybrid_search",
    "retrieve_relevant_chunks",
    "search",
]
