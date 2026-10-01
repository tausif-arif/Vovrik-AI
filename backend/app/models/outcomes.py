"""Leads, action events and feedback.

Every action click is a `LeadEvent`, including clicks that do not produce a
lead (a phone call, a WhatsApp message). Those are still the signal a business
cares about most.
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
    SmallInteger,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Lead(TimestampMixin, Base):
    """A structured enquiry, RFQ or appointment request.

    `payload` shape is declared by the vertical pack, so the steel pack can
    require grade and quantity while tourism does not.
    """

    __tablename__ = "lead"
    __table_args__ = (
        CheckConstraint(
            "status IN ('new','contacted','qualified','won','lost','spam')", name="status_valid"
        ),
        Index("ix_lead_tenant_status", "tenant_id", "status", "created_at"),
        Index("ix_lead_unforwarded", "tenant_id", "created_at",
              postgresql_where=text("forwarded_at IS NULL")),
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
        UUID(as_uuid=True), ForeignKey("conversation.id", ondelete="SET NULL")
    )
    trace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trace.id", ondelete="SET NULL")
    )
    # 'enquiry', 'rfq', 'appointment_request', 'handoff' (pack-declared).
    lead_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="new")
    contact_name: Mapped[str | None] = mapped_column(String(255))
    contact_phone: Mapped[str | None] = mapped_column(String(32))
    contact_email: Mapped[str | None] = mapped_column(String(320))
    notes: Mapped[str | None] = mapped_column(Text)
    forwarded_to: Mapped[str | None] = mapped_column(String(255))
    forwarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LeadEvent(Base):
    """One row per user interaction that shows intent."""

    __tablename__ = "lead_event"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('whatsapp_click','call_click','enquiry_submit','rfq_submit',"
            "'appointment_submit','handoff_request','item_view','result_click')",
            name="event_type_valid",
        ),
        CheckConstraint("target_kind IN ('tenant','item')", name="target_kind_valid"),
        Index("ix_lead_event_tenant_created", "tenant_id", "created_at"),
        Index("ix_lead_event_conversation", "conversation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lead.id", ondelete="CASCADE")
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversation.id", ondelete="SET NULL")
    )
    trace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trace.id", ondelete="SET NULL")
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("message.id", ondelete="SET NULL")
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_kind: Mapped[str | None] = mapped_column(String(16))
    target_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    source: Mapped[str] = mapped_column(String(16), nullable=False, server_default="widget")
    # The filters and dates used to build the prefilled WhatsApp message.
    meta: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )


class Feedback(Base):
    """Star rating + tags + optional comment, linked to the full trace.

    Only offered at natural endpoints, and `conversation.feedback_state` makes
    sure we never ask twice in the same conversation.
    """

    __tablename__ = "feedback"
    __table_args__ = (
        CheckConstraint("rating IS NULL OR (rating >= 1 AND rating <= 5)", name="rating_valid"),
        CheckConstraint(
            "trigger IN ('idle','action_click','thanks','widget_close','manual','handoff')",
            name="trigger_valid",
        ),
        CheckConstraint(
            "review_status IN "
            "('none','queued','in_review','resolved','promoted_to_eval','discarded')",
            name="review_status_valid",
        ),
        Index("ix_feedback_tenant_created", "tenant_id", "created_at"),
        # The human review queue.
        Index("ix_feedback_review_queue", "tenant_id", "created_at",
              postgresql_where=text("review_status = 'queued'")),
        Index("ix_feedback_low_rating", "tenant_id", "created_at",
              postgresql_where=text("rating <= 2")),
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
        UUID(as_uuid=True), ForeignKey("conversation.id", ondelete="SET NULL")
    )
    trace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trace.id", ondelete="SET NULL")
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("message.id", ondelete="SET NULL")
    )
    rating: Mapped[int | None] = mapped_column(SmallInteger)
    tags: Mapped[list[str]] = mapped_column(
            ARRAY(String(64)),
            nullable=False,
            server_default=text("'{}'"),
            default=list,
        )
    comment: Mapped[str | None] = mapped_column(Text)
    trigger: Mapped[str] = mapped_column(String(16), nullable=False, server_default="idle")
    review_status: Mapped[str] = mapped_column(String(24), nullable=False, server_default="none")
    promoted_eval_case_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
