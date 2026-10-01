"""Versioned configuration: packs, domain profiles, prompt versions, vector state.

Nothing in here is ever edited in place. A change creates version N+1, and the
active row is flipped, so any past trace can be reproduced exactly.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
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
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class VerticalPack(Base):
    """Platform-level definition of an industry. Shared by all tenants.

    Lives in the database rather than in Python so a pack can be versioned and
    rolled back like everything else, and so a client-specific tweak never
    requires a deploy.
    """

    __tablename__ = "vertical_pack"
    __table_args__ = (UniqueConstraint("slug", "version"),)

    # slug alone is the primary key, because a tenant points at one pack slug.
    # version records which revision of that pack's definition is loaded, so a
    # pack change can be rolled back without touching tenant rows.
    slug: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    # Entities, filter schema, card types, action policy, guardrails.
    definition: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )


class DomainProfile(TimestampMixin, Base):
    """The tenant's own words about their business.

    This is what turns "a tourism assistant" into "an assistant for a specific
    city travel site". version + published_at give us rollback.
    """

    __tablename__ = "domain_profile"
    __table_args__ = (
        UniqueConstraint("tenant_id", "version"),
        Index(
            "ix_domain_profile_active",
            "tenant_id",
            postgresql_where="is_active",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user.id", ondelete="SET NULL")
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")


class PromptVersion(Base):
    """One version of one prompt component.

    component: 'core' (platform), 'pack' (industry) or 'tenant' (client).
    tenant_id is NULL for core, vertical_pack_slug is NULL for core/tenant.
    """

    __tablename__ = "prompt_version"
    __table_args__ = (
        CheckConstraint("component IN ('core','pack','tenant')", name="component_valid"),
        Index("ix_prompt_version_active", "tenant_id", "component", postgresql_where="is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE")
    )
    vertical_pack_slug: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("vertical_pack.slug")
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    component: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")


class VectorIndexState(Base):
    """Which embedding model a tenant's Pinecone vectors were built with.

    Without this, switching embedding models mid-flight produces silently wrong
    retrieval. With it, we can detect a partial re-index and roll back.
    """

    __tablename__ = "vector_index_state"
    __table_args__ = (
        CheckConstraint(
            "state IN ('pending','building','ready','stale','error')", name="state_valid"
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), primary_key=True
    )
    index_name: Mapped[str] = mapped_column(String(128), nullable=False)
    namespace: Mapped[str] = mapped_column(String(255), nullable=False)
    embed_model: Mapped[str] = mapped_column(String(128), nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    rerank_model: Mapped[str | None] = mapped_column(String(128))
    # Bumped to force a clean cutover between two embedding generations.
    generation: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    vector_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    item_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_full_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_incremental_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    state: Mapped[str] = mapped_column(String(16), nullable=False, server_default="pending")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
