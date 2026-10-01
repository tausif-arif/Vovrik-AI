"""Eval cases, runs and results.

Runs are stored per provider and per model, because a prompt tuned on Groq and
evaluated only on Groq is exactly the failure mode the brief warns about.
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


class EvalCase(TimestampMixin, Base):
    """One expected behaviour.

    `expect` is a rubric, not an exact string: must_say, must_not_say,
    expected_item_ids, expected_intent, min_quality_score.
    """

    __tablename__ = "eval_case"
    __table_args__ = (
        CheckConstraint(
            "source IN ('manual','mined','feedback','generated')", name="source_valid"
        ),
        Index("ix_eval_case_tenant", "tenant_id", postgresql_where=text("is_active")),
        # Safety cases are never sampled out of a run: enforced by the database.
        Index("ix_eval_case_safety", "tenant_id", "category",
              postgresql_where=text("is_safety AND is_active")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    input: Mapped[str] = mapped_column(Text, nullable=False)
    input_history: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'"), default=list
    )
    locale: Mapped[str] = mapped_column(String(8), nullable=False, server_default="en")
    chips: Mapped[list[str]] = mapped_column(
            ARRAY(String(128)),
            nullable=False,
            server_default=text("'{}'"),
            default=list,
        )
    location: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    expect: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, server_default="general")
    # Injection, hallucination and isolation cases always run.
    is_safety: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    source: Mapped[str] = mapped_column(String(16), nullable=False, server_default="manual")
    source_ref: Mapped[str | None] = mapped_column(String(255))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user.id", ondelete="SET NULL")
    )


class EvalRun(Base):
    __tablename__ = "eval_run"
    __table_args__ = (
        CheckConstraint(
            "status IN ('running','completed','failed','aborted')", name="status_valid"
        ),
        Index("ix_eval_run_tenant", "tenant_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    # 'golden', 'safety', 'smoke'
    suite: Mapped[str] = mapped_column(String(32), nullable=False)
    provider: Mapped[str] = mapped_column(String(16), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    case_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    passed_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    score_avg: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    total_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), nullable=False, server_default="0", default=Decimal("0")
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="running")
    detail: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    started_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EvalResult(Base):
    __tablename__ = "eval_result"
    __table_args__ = (
        UniqueConstraint("eval_run_id", "eval_case_id"),
        Index("ix_eval_result_case", "tenant_id", "eval_case_id", "created_at"),
        Index("ix_eval_result_failed", "eval_run_id", postgresql_where=text("NOT passed")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    eval_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_run.id", ondelete="CASCADE"), nullable=False
    )
    eval_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_case.id", ondelete="CASCADE"), nullable=False
    )
    passed: Mapped[bool] = mapped_column(nullable=False)
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    judge_model: Mapped[str | None] = mapped_column(String(128))
    judge_reason: Mapped[str | None] = mapped_column(Text)
    response: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    trace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trace.id", ondelete="SET NULL")
    )
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(12, 6), nullable=False, server_default="0", default=Decimal("0")
    )
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
