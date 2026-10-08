"""Knowledge Database Models.

Entities:
---------
1. KnowledgeDocument:
   - Root document entity representing knowledge sources (PDF, web crawl, manual text, FAQ).
   - Holds the raw extracted text and a SHA-256 checksum to ensure idempotent re-ingestion.
2. KnowledgeChunk:
   - Atomic text units partitioned on sentence boundaries for vector search and LLM quoting.
   - Contains PostgreSQL TSVECTOR search vectors for hybrid full-text search and tracks Pinecone indexing state.
"""

from __future__ import annotations

from app.models.knowledge import KnowledgeChunk, KnowledgeDocument

__all__ = [
    "KnowledgeChunk",
    "KnowledgeDocument",
]
