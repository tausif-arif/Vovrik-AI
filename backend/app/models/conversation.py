"""Conversations and messages.

Memory (last-N turns, rolling summary, extracted slots) lives here rather than
in the model context, so it survives restarts, is inspectable by humans, and can
be deleted on a retention schedule.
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
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Conversation(Base):
    __tablename__ = "conversation"
    __table_args__ = (
        CheckConstraint(
            "channel IN ('widget','hosted_page','whatsapp','webview','internal')",
            name="channel_valid",
        ),
        CheckConstraint(
            "feedback_state IN ('none','offered','submitted','declined')",
            name="feedback_state_valid"
        ),
        UniqueConstraint("tenant_id", "session_id"),
        Index("ix_conversation_activity", "tenant_id", "last_activity_at"),
        Index("ix_conversation_open", "tenant_id", "last_activity_at",
              postgresql_where=text("closed_at IS NULL AND feedback_state = 'none'")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    # Issued by the gateway in the widget session JWT. Never taken from a body.
    session_id: Mapped[str] = mapped_column(String(128), nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False, server_default="widget")
    # HMAC of IP + user agent. We can recognise a returning visitor without
    # storing a personal identifier.
    visitor_hash: Mapped[str | None] = mapped_column(String(64))
    locale: Mapped[str] = mapped_column(String(8), nullable=False, server_default="en")
    vertical_pack_slug: Mapped[str] = mapped_column(String(64), nullable=False)

    # Extracted slots, summary and resolved references.
    state: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    rolling_summary: Mapped[str | None] = mapped_column(Text)
    summary_upto_message_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    message_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    lead_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    # The feedback prompt fires at most once per conversation.
    feedback_state: Mapped[str] = mapped_column(String(16), nullable=False, server_default="none")

    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )


class Message(Base):
    __tablename__ = "message"
    __table_args__ = (
        CheckConstraint("role IN ('user','assistant','system','tool')", name="role_valid"),
        UniqueConstraint("conversation_id", "seq"),
        Index("ix_message_tenant_created", "tenant_id", "created_at"),
        Index("ix_message_trace", "trace_id", postgresql_where=text("trace_id IS NOT NULL")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversation.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str | None] = mapped_column(String(64))
    # True when PII was stripped before the text went to an LLM provider.
    is_redacted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    meta: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    trace_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
