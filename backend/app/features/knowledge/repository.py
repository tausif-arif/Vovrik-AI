"""Database access repository for knowledge documents and chunk entities.

Encapsulates all database statements for the knowledge domain.
All queries are tenant-scoped, parameter-bound, and written clearly without cryptic shorthand.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import KnowledgeChunk, KnowledgeDocument


class KnowledgeRepository:
    """Manages database interactions for knowledge documents and text chunks."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -------------------------------------------------------------------------
    # Document Queries & Mutations
    # -------------------------------------------------------------------------

    async def list_documents(
        self,
        tenant_id: uuid.UUID,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[tuple[KnowledgeDocument, int, int]]:
        """List knowledge documents with aggregated chunk counts (total and indexed).
        
        Returns:
            Sequence of tuples: (document, total_chunks, indexed_chunks)
        """
        stmt = (
            select(
                KnowledgeDocument,
                func.count(KnowledgeChunk.id).label("total_chunks"),
                func.count(KnowledgeChunk.id)
                .filter(KnowledgeChunk.embedding_state == "indexed")
                .label("indexed_chunks"),
            )
            .outerjoin(KnowledgeChunk, KnowledgeChunk.document_id == KnowledgeDocument.id)
            .where(KnowledgeDocument.tenant_id == tenant_id)
        )

        if status:
            stmt = stmt.where(KnowledgeDocument.status == status)

        stmt = (
            stmt.group_by(KnowledgeDocument.id)
            .order_by(KnowledgeDocument.created_at.desc())
            .limit(limit)
            .offset(offset)
        )

        result = await self.session.execute(stmt)
        return result.all()

    async def get_document(
        self, tenant_id: uuid.UUID, document_id: uuid.UUID
    ) -> KnowledgeDocument | None:
        """Fetch a single knowledge document by ID, scoped to the tenant."""
        stmt = select(KnowledgeDocument).where(
            KnowledgeDocument.tenant_id == tenant_id,
            KnowledgeDocument.id == document_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_document_by_checksum(
        self, tenant_id: uuid.UUID, checksum: str
    ) -> KnowledgeDocument | None:
        """Find an existing document with identical content to prevent duplicates."""
        stmt = select(KnowledgeDocument).where(
            KnowledgeDocument.tenant_id == tenant_id,
            KnowledgeDocument.checksum == checksum,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_document(
        self,
        tenant_id: uuid.UUID,
        title: str,
        text: str,
        source_type: str = "manual",
        source_ref: str | None = None,
        checksum: str | None = None,
        language: str = "en",
    ) -> KnowledgeDocument:
        """Persist a new knowledge document record."""
        document = KnowledgeDocument(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            title=title.strip()[:512],
            source_type=source_type,
            source_ref=source_ref,
            language=language,
            raw_text=text,
            checksum=checksum,
            status="active",
        )
        self.session.add(document)
        await self.session.flush()
        return document

    async def delete_document(self, document: KnowledgeDocument) -> None:
        """Delete a document and cascade deletion to its chunks."""
        await self.session.delete(document)
        await self.session.flush()

    async def delete_document_chunks(
        self, tenant_id: uuid.UUID, document_id: uuid.UUID
    ) -> None:
        """Remove all existing chunks for a document before re-chunking."""
        stmt = delete(KnowledgeChunk).where(
            KnowledgeChunk.tenant_id == tenant_id,
            KnowledgeChunk.document_id == document_id,
        )
        await self.session.execute(stmt)
        await self.session.flush()

    async def count_documents(self, tenant_id: uuid.UUID) -> int:
        """Count active documents belonging to the tenant."""
        stmt = (
            select(func.count(KnowledgeDocument.id))
            .where(
                KnowledgeDocument.tenant_id == tenant_id,
                KnowledgeDocument.status == "active",
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one() or 0

    # -------------------------------------------------------------------------
    # Chunk Queries & Mutations
    # -------------------------------------------------------------------------

    async def create_chunks(
        self,
        tenant_id: uuid.UUID,
        document_id: uuid.UUID,
        chunks_data: list[tuple[int, str]],
    ) -> list[KnowledgeChunk]:
        """Insert a batch of partitioned text chunks for a document.
        
        Args:
            chunks_data: List of (ordinal, content) tuples.
        """
        created_chunks: list[KnowledgeChunk] = []
        for ordinal, content in chunks_data:
            chunk = KnowledgeChunk(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                document_id=document_id,
                ordinal=ordinal,
                content=content,
                embedding_state="pending",
            )
            self.session.add(chunk)
            created_chunks.append(chunk)

        await self.session.flush()
        return created_chunks

    async def list_chunks(
        self,
        tenant_id: uuid.UUID,
        document_id: uuid.UUID | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> Sequence[KnowledgeChunk]:
        """Fetch chunks for a specific document or all tenant chunks ordered by ordinal."""
        stmt = select(KnowledgeChunk).where(KnowledgeChunk.tenant_id == tenant_id)

        if document_id is not None:
            stmt = stmt.where(KnowledgeChunk.document_id == document_id)

        stmt = stmt.order_by(KnowledgeChunk.document_id, KnowledgeChunk.ordinal)
        stmt = stmt.limit(limit).offset(offset)

        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_document_chunks(
        self, tenant_id: uuid.UUID, document_id: uuid.UUID
    ) -> Sequence[KnowledgeChunk]:
        """Fetch all chunks for a document ordered by ordinal."""
        stmt = (
            select(KnowledgeChunk)
            .where(
                KnowledgeChunk.tenant_id == tenant_id,
                KnowledgeChunk.document_id == document_id,
            )
            .order_by(KnowledgeChunk.ordinal.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def mark_chunks_indexed(
        self,
        chunk_ids: Sequence[uuid.UUID],
        embedding_version: int | None = 1,
    ) -> None:
        """Mark a list of chunks as indexed in the vector store."""
        if not chunk_ids:
            return

        stmt = (
            update(KnowledgeChunk)
            .where(KnowledgeChunk.id.in_(chunk_ids))
            .values(
                embedding_state="indexed",
                embedding_version=embedding_version,
            )
        )
        await self.session.execute(stmt)
        await self.session.flush()

    async def count_chunks(
        self,
        tenant_id: uuid.UUID,
        embedding_state: str | None = None,
    ) -> int:
        """Count chunks for the tenant, optionally filtered by indexing state."""
        stmt = select(func.count(KnowledgeChunk.id)).where(KnowledgeChunk.tenant_id == tenant_id)
        if embedding_state:
            stmt = stmt.where(KnowledgeChunk.embedding_state == embedding_state)

        result = await self.session.execute(stmt)
        return result.scalar_one() or 0
