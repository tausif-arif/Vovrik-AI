"""Knowledge documents and chunks.

The full text of every document is kept here. Pinecone holds vectors only, so
changing the embedding model or rebuilding an index is always possible from
Postgres alone.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class KnowledgeDocument(TimestampMixin, Base):
    __tablename__ = "knowledge_document"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('manual','url','pdf','html','csv','menu')", name="source_type_valid"
        ),
        CheckConstraint("status IN ('active','archived')", name="status_valid"),
        Index("ix_knowledge_document_tenant", "tenant_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    source_type: Mapped[str] = mapped_column(String(16), nullable=False, server_default="manual")
    source_ref: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(8), nullable=False, server_default="en")
    # Full extracted text, retained. Re-chunking and re-embedding start here.
    raw_text: Mapped[str | None] = mapped_column(Text)
    checksum: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="active")


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunk"
    __table_args__ = (
        CheckConstraint(
            "embedding_state IN ('pending','indexed','stale','failed')",
            name="embedding_state_valid"
        ),
        UniqueConstraint("document_id", "ordinal"),
        Index("ix_knowledge_chunk_embed", "tenant_id", "embedding_state"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_document.id", ondelete="CASCADE"), nullable=False
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    # Never truncated: the full sentence matters for a quoted answer.
    content: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int | None] = mapped_column(Integer)
    char_start: Mapped[int | None] = mapped_column(Integer)
    char_end: Mapped[int | None] = mapped_column(Integer)
    embedding_state: Mapped[str] = mapped_column(
            String(16),
            nullable=False,
            server_default="pending",
        )
    embedding_version: Mapped[int | None] = mapped_column(Integer)
    # Maintained by a database trigger, never by application code: a chunk written by
    # psql or a future worker then stays searchable without that writer knowing.
    # Declared here so autogenerate sees a column it must not propose dropping.
    search_vector: Mapped[str | None] = mapped_column(TSVECTOR, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
