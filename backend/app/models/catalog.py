"""Catalog: tags, items, item-tag links.

Everything vertical-specific lives in `CatalogItem.attributes` (jsonb). The pack
declares which keys are filterable and which are renderable, so no new industry
needs a table.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    ARRAY,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Tag(Base):
    """`riverside`, `veg_only`, `senior_friendly`.

    `synonyms` carries the Hinglish aliases ("sasta", "family hotel"). They are
    folded into `search_text`, which is what we actually embed, so tagging
    improves retrieval more than a better embedding model would.
    """

    __tablename__ = "tag"
    __table_args__ = (
        UniqueConstraint("tenant_id", "slug"),
        Index("ix_tag_tenant_entity", "tenant_id", "entity_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    slug: Mapped[str] = mapped_column(String(128), nullable=False)
    # NULL means the tag applies to every entity type in this tenant.
    entity_type: Mapped[str | None] = mapped_column(String(64))
    synonyms: Mapped[list[str]] = mapped_column(
            ARRAY(String(128)),
            nullable=False,
            server_default=text("'{}'"),
            default=list,
        )
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )


class CatalogItem(TimestampMixin, Base):
    """A stay, a place, a restaurant, a product, a doctor. One table, all packs.

    Price and availability state are set by the backend from the tenant's data
    source. The model can never write them.
    """

    __tablename__ = "catalog_item"
    __table_args__ = (
        CheckConstraint(
            "price_state IN ('live','on_request','unknown','stale')", name="price_state_valid"
        ),
        CheckConstraint(
            "availability_state IN ('available','limited','unavailable','unknown')",
            name="availability_state_valid",
        ),
        CheckConstraint("status IN ('active','draft','archived')", name="status_valid"),
        CheckConstraint(
            "embedding_state IN ('pending','indexed','stale','failed')",
            name="embedding_state_valid"
        ),
        UniqueConstraint("tenant_id", "slug"),
        # The core search: tenant + type + published, in that order.
        Index(
            "ix_catalog_item_tenant_type_status",
            "tenant_id",
            "entity_type",
            "status",
            postgresql_where=text("is_published"),
        ),
        Index("ix_catalog_item_attributes_gin", "attributes", postgresql_using="gin",
              postgresql_ops={"attributes": "jsonb_path_ops"}),
        Index("ix_catalog_item_name_trgm", "name", postgresql_using="gin",
              postgresql_ops={"name": "gin_trgm_ops"}),
        # Makes re-import from CSV or a client API idempotent.
        Index(
            "uq_catalog_item_external_ref",
            "tenant_id",
            "entity_type",
            "external_ref",
            unique=True,
            postgresql_where=text("external_ref IS NOT NULL"),
        ),
        Index(
            "ix_catalog_item_embedding_state",
            "tenant_id",
            "embedding_state",
            postgresql_where=text("is_published"),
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
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    # The id this item has in the client's own system (Laravel, ERP, ...).
    external_ref: Mapped[str | None] = mapped_column(String(255))
    slug: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    headline: Mapped[str | None] = mapped_column(String(512))
    description: Mapped[str | None] = mapped_column(Text)

    # Typed per the pack's filter schema. Unknown keys are never rendered.
    attributes: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )

    price_state: Mapped[str] = mapped_column(String(16), nullable=False, server_default="unknown")
    price_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    price_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str | None] = mapped_column(String(3))
    price_as_of: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    availability_state: Mapped[str] = mapped_column(
            String(16),
            nullable=False,
            server_default="unknown",
        )
    # {phone, whatsapp, email, website}
    contact: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    # {lat, lng, address, landmark, landmark_id, distance_m}
    location: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    media: Mapped[list[dict[str, Any]]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="[]",
            default=list,
        )

    # Generated from name + headline + description + tag synonyms. This is what
    # we embed, so it is the main lever on retrieval quality.
    search_text: Mapped[str | None] = mapped_column(Text)
    source: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )

    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="active")
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    embedding_state: Mapped[str] = mapped_column(
            String(16),
            nullable=False,
            server_default="pending",
        )
    embedding_version: Mapped[int | None] = mapped_column(Integer)


class CatalogItemTag(Base):
    __tablename__ = "catalog_item_tag"
    __table_args__ = (Index("ix_catalog_item_tag_tag", "tenant_id", "tag_id"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), primary_key=True
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("catalog_item.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tag.id", ondelete="CASCADE"), primary_key=True
    )
