"""Traces, tool calls, usage metering and content gaps.

These tables are the system of record for observability. Langfuse mirrors them
for human comfort, but the trace viewer, the eval harness and cost reports read
from here, so nothing breaks when tracing is unconfigured or unavailable.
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

from app.db.base import Base


class Trace(Base):
    """One turn. Created at the start of the turn, updated as it progresses."""

    __tablename__ = "trace"
    __table_args__ = (
        CheckConstraint(
            "status IN ('completed','failed','budget_exceeded','aborted','cached')",
            name="status_valid",
        ),
        Index("ix_trace_tenant_created", "tenant_id", "created_at"),
        Index("ix_trace_conversation", "conversation_id", "created_at"),
        Index("ix_trace_tenant_status", "tenant_id", "status", "created_at"),
        # Sparse subsets, so these stay small and make the reports index-only.
        Index("ix_trace_zero_result", "tenant_id", "created_at",
              postgresql_where=text("zero_result")),
        Index(
            "ix_trace_failed",
            "tenant_id",
            "created_at",
            postgresql_where=text("status IN ('failed','budget_exceeded','aborted')"),
        ),
        Index("ix_trace_langfuse", "langfuse_trace_id",
              postgresql_where=text("langfuse_trace_id IS NOT NULL")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversation.id", ondelete="CASCADE")
    )
    session_id: Mapped[str] = mapped_column(String(128), nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False, server_default="widget")
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    locale: Mapped[str | None] = mapped_column(String(8))

    user_message: Mapped[str | None] = mapped_column(Text)
    # The validated TurnUnderstanding, stored for the trace viewer and evals.
    understanding: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # Exactly what the widget rendered. Diffable and reproducible.
    response_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    provider: Mapped[str] = mapped_column(String(16), nullable=False)
    models: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    prompt_version_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=False, server_default=text("'{}'"), default=list
    )
    pack_version: Mapped[int | None] = mapped_column(Integer)

    steps: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default="completed")
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)

    latency_ms_total: Mapped[int | None] = mapped_column(Integer)
    latency_ms_first_token: Mapped[int | None] = mapped_column(Integer)
    ttfb_ms: Mapped[int | None] = mapped_column(Integer)

    tool_calls_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    cached_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), nullable=False, server_default="0", default=Decimal("0")
    )

    # Feeds the per-tenant content-gaps report.
    zero_result: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    cache_hit: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    truncated: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    langfuse_trace_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )


class ToolCall(Base):
    __tablename__ = "tool_call"
    __table_args__ = (
        Index("ix_tool_call_trace", "trace_id", "step"),
        Index("ix_tool_call_name", "tenant_id", "tool_name", "created_at"),
        Index("ix_tool_call_failure", "tenant_id", "created_at", postgresql_where=text("NOT ok")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    trace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trace.id", ondelete="CASCADE"), nullable=False
    )
    step: Mapped[int] = mapped_column(Integer, nullable=False)
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False)
    arguments: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    result_count: Mapped[int | None] = mapped_column(Integer)
    # Ids are kept so the trace viewer can show exactly what was returned.
    result_ids: Mapped[list[uuid.UUID]] = mapped_column(
        ARRAY(UUID(as_uuid=True)), nullable=False, server_default=text("'{}'"), default=list
    )
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    error_code: Mapped[str | None] = mapped_column(String(64))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), nullable=False, server_default="0", default=Decimal("0")
    )
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )


class UsageRecord(Base):
    """One row per LLM or embedding call. The raw material for cost reports."""

    __tablename__ = "usage_record"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('understand','compose','summarize','judge','map','embed','rerank')",
            name="purpose_valid",
        ),
        Index("ix_usage_tenant_created", "tenant_id", "created_at"),
        Index("ix_usage_tenant_model", "tenant_id", "model", "created_at"),
        # Budget checks sum today's tokens for one tenant; INCLUDE makes that an
        # index-only scan.
        Index(
            "ix_usage_tenant_day",
            "tenant_id",
            "created_at",
            postgresql_include=["input_tokens", "output_tokens", "cost_usd"],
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
    trace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trace.id", ondelete="CASCADE")
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversation.id", ondelete="SET NULL")
    )
    provider: Mapped[str] = mapped_column(String(16), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    purpose: Mapped[str] = mapped_column(String(16), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    cached_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), nullable=False, server_default="0", default=Decimal("0")
    )
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )


class ContentGap(Base):
    """A query that found nothing. Deduplicated per tenant by query hash.

    Zero-result queries plus feedback are how we tell a client their catalog is
    missing things, rather than guessing.
    """

    __tablename__ = "content_gap"
    __table_args__ = (
        UniqueConstraint("tenant_id", "query_hash"),
        Index("ix_content_gap_tenant_last", "tenant_id", "last_seen_at"),
        Index("ix_content_gap_count", "tenant_id", "occurrences"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    trace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trace.id", ondelete="SET NULL")
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversation.id", ondelete="SET NULL")
    )
    normalized_query: Mapped[str] = mapped_column(Text, nullable=False)
    query_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    intent: Mapped[str | None] = mapped_column(String(64))
    constraints: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    # Which soft constraints were dropped, so the report can suggest data.
    relaxed_constraints: Mapped[list[str]] = mapped_column(
        ARRAY(String(64)), nullable=False, server_default=text("'{}'"), default=list
    )
    asked_question: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    occurrences: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
