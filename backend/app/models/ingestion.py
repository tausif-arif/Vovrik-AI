"""Ingestion jobs and staged rows.

Rows are staged, reviewed and only then committed, so a bad import never
damages a live catalog. `external_ref` uniqueness is what makes re-running an
import a no-op.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class IngestionJob(Base):
    __tablename__ = "ingestion_job"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('csv','sheet','api','manual','pdf','html')", name="source_type_valid"
        ),
        CheckConstraint(
            "status IN ('queued','running','awaiting_review','completed','failed','cancelled')",
            name="status_valid",
        ),
        Index("ix_ingestion_job_tenant", "tenant_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    vertical_pack_slug: Mapped[str | None] = mapped_column(
            String(64),
            ForeignKey("vertical_pack.slug"),
        )
    source_type: Mapped[str] = mapped_column(String(16), nullable=False)
    source_ref: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default="queued")

    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    processed_rows: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_rows: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    updated_rows: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    rejected_rows: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    # LLM suggestion, human-confirmed. Nothing is written until confirmed.
    column_mapping: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    tag_suggestions: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    stats: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    error: Mapped[str | None] = mapped_column(Text)

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IngestionRow(Base):
    __tablename__ = "ingestion_row"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('pending','create','update','skip','invalid')", name="decision_valid"
        ),
        UniqueConstraint("job_id", "ordinal"),
        Index("ix_ingestion_row_job_decision", "job_id", "decision"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ingestion_job.id", ondelete="CASCADE"), nullable=False
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    raw: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    normalized: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    decision: Mapped[str] = mapped_column(String(16), nullable=False, server_default="pending")
    item_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("catalog_item.id", ondelete="SET NULL")
    )
    errors: Mapped[list[str]] = mapped_column(
            ARRAY(Text),
            nullable=False,
            server_default=text("'{}'"),
            default=list,
        )
    warnings: Mapped[list[str]] = mapped_column(
            ARRAY(Text),
            nullable=False,
            server_default=text("'{}'"),
            default=list,
        )
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
