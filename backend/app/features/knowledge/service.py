"""Business logic and workflow orchestration for the knowledge domain.

Coordinates:
1. Document text ingestion, sentence-level chunking, and deduplication.
2. Multimodal file processing (PDF, CSV, TSV, TXT, HTML, JSON).
3. Hybrid vector synchronization with Pinecone (falls back gracefully to Postgres full-text search).
"""

from __future__ import annotations

import hashlib
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound, ValidationFailed
from app.features.knowledge.models import KnowledgeDocument
from app.features.knowledge.repository import KnowledgeRepository
from app.features.knowledge.schemas import (
    ChunkResponse,
    DocumentCreateRequest,
    DocumentResponse,
    IngestResultResponse,
)
from app.services.documents import extract
from app.services.ingest import chunk_text


def calculate_checksum(text: str) -> str:
    """Compute SHA-256 hex digest for document idempotency."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class KnowledgeService:
    """Coordinates business operations for knowledge documents and chunks."""

    def __init__(
        self, session: AsyncSession, repo: KnowledgeRepository | None = None
    ) -> None:
        self.session = session
        self.repo = repo or KnowledgeRepository(session)

    # -------------------------------------------------------------------------
    # Document Retrieval
    # -------------------------------------------------------------------------

    async def list_documents(
        self,
        tenant_id: uuid.UUID,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[DocumentResponse]:
        """Fetch all knowledge documents for a tenant, including chunk stats."""
        rows = await self.repo.list_documents(
            tenant_id=tenant_id, status=status, limit=limit, offset=offset
        )
        return [
            DocumentResponse(
                id=str(doc.id),
                title=doc.title,
                source_type=doc.source_type,
                status=doc.status,
                checksum=doc.checksum,
                chunks=total_chunks,
                indexed=indexed_chunks,
                created_at=doc.created_at,
            )
            for doc, total_chunks, indexed_chunks in rows
        ]

    async def get_document(
        self, tenant_id: uuid.UUID, document_id: uuid.UUID
    ) -> DocumentResponse:
        """Fetch an individual knowledge document with chunk counts."""
        doc = await self.repo.get_document(tenant_id, document_id)
        if doc is None:
            raise NotFound("knowledge_document", str(document_id))

        total_chunks = await self.repo.count_chunks(tenant_id)
        indexed_chunks = await self.repo.count_chunks(tenant_id, embedding_state="indexed")

        return DocumentResponse(
            id=str(doc.id),
            title=doc.title,
            source_type=doc.source_type,
            status=doc.status,
            checksum=doc.checksum,
            chunks=total_chunks,
            indexed=indexed_chunks,
            created_at=doc.created_at,
        )

    # -------------------------------------------------------------------------
    # Chunk Retrieval
    # -------------------------------------------------------------------------

    async def list_chunks(
        self,
        tenant_id: uuid.UUID,
        document_id: uuid.UUID | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> list[ChunkResponse]:
        """Fetch text chunks, optionally filtered by parent document."""
        chunks = await self.repo.list_chunks(
            tenant_id=tenant_id, document_id=document_id, limit=limit, offset=offset
        )
        return [
            ChunkResponse(
                id=str(c.id),
                document_id=str(c.document_id),
                ordinal=c.ordinal,
                content=c.content,
                embedding_state=c.embedding_state,
                embedding_version=c.embedding_version,
                token_count=c.token_count,
                created_at=c.created_at,
            )
            for c in chunks
        ]

    # -------------------------------------------------------------------------
    # Document Ingestion & Vector Indexing
    # -------------------------------------------------------------------------

    async def ingest_text(
        self,
        tenant_id: uuid.UUID,
        title: str,
        text: str,
        source_type: str = "manual",
        source_ref: str | None = None,
        embeddings: Any | None = None,
        vectors: Any | None = None,
    ) -> IngestResultResponse:
        """Ingest text into the knowledge base, split into sentence chunks, and index vectors.
        
        Idempotent: If a document with the exact same content exists, returns without re-chunking.
        """
        clean_text = text.strip()
        if len(clean_text) < 20:
            raise ValidationFailed("Document text must contain at least 20 characters.")

        digest = calculate_checksum(clean_text)

        # 1. Check idempotency
        existing = await self.repo.get_document_by_checksum(tenant_id, digest)
        if existing is not None:
            return IngestResultResponse(
                id=str(existing.id),
                title=existing.title,
                created=False,
                chunks_indexed=0,
                note="Document content already exists in the knowledge base.",
            )

        # 2. Persist Document record
        document = await self.repo.create_document(
            tenant_id=tenant_id,
            title=title.strip()[:512],
            text=clean_text,
            source_type=source_type,
            source_ref=source_ref,
            checksum=digest,
        )

        # 3. Partition text into sentence chunks
        raw_chunks = chunk_text(clean_text)
        chunks_data = [(c.ordinal, c.content) for c in raw_chunks]
        created_chunks = await self.repo.create_chunks(tenant_id, document.id, chunks_data)

        # 4. Vector store indexing
        indexed_count = 0
        indexing_note = "stored and full-text searchable in PostgreSQL"

        if embeddings is not None and vectors is not None and created_chunks:
            try:
                # Remove prior revision vectors if any
                await vectors.delete_document(str(tenant_id), str(document.id))

                # Embed chunk text
                embedded = await embeddings.embed(
                    [chunk.content for chunk in created_chunks], input_type="passage"
                )

                # Upsert into Pinecone
                vector_tuples = [
                    (
                        str(chunk.id),
                        item.vector,
                        {
                            "chunk_id": str(chunk.id),
                            "document_id": str(document.id),
                            "tenant_id": str(tenant_id),
                            "ordinal": str(chunk.ordinal),
                        },
                    )
                    for chunk, item in zip(created_chunks, embedded, strict=True)
                ]
                await vectors.upsert(str(tenant_id), vector_tuples)

                # Update database states
                chunk_ids = [chunk.id for chunk in created_chunks]
                await self.repo.mark_chunks_indexed(chunk_ids, embedding_version=1)
                indexed_count = len(created_chunks)
                indexing_note = f"indexed {indexed_count} chunks for semantic search"
            except Exception:
                # Fallback gracefully to Postgres full-text search
                indexing_note = "stored in PostgreSQL; vector index is temporarily offline"

        return IngestResultResponse(
            id=str(document.id),
            title=document.title,
            created=True,
            chunks_indexed=indexed_count,
            note=indexing_note,
        )

    async def ingest_file(
        self,
        tenant_id: uuid.UUID,
        filename: str,
        file_bytes: bytes,
        embeddings: Any | None = None,
        vectors: Any | None = None,
    ) -> IngestResultResponse:
        """Parse an uploaded document file (PDF, CSV, TXT, HTML, JSON) and ingest it."""
        extracted = extract(filename, file_bytes)
        return await self.ingest_text(
            tenant_id=tenant_id,
            title=extracted.title or filename,
            text=extracted.text,
            source_type=extracted.source_type,
            source_ref=filename,
            embeddings=embeddings,
            vectors=vectors,
        )

    async def delete_document(
        self,
        tenant_id: uuid.UUID,
        document_id: uuid.UUID,
        vectors: Any | None = None,
    ) -> None:
        """Delete a knowledge document and purge its corresponding Pinecone vectors."""
        document = await self.repo.get_document(tenant_id, document_id)
        if document is None:
            raise NotFound("knowledge_document", str(document_id))

        if vectors is not None:
            try:
                await vectors.delete_document(str(tenant_id), str(document_id))
            except Exception:
                pass

        await self.repo.delete_document(document)
