"""Admin users and tenant memberships."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class User(TimestampMixin, Base):
    """Password login with argon2id. No external identity provider."""

    __tablename__ = "user"

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # True = our own staff, can see every tenant via the internal API.
    is_internal_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    failed_login_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Case-insensitive uniqueness without depending on citext.
    __table_args__ = (Index("uq_user_email_lower", text("lower(email)"), unique=True),)


class Membership(TimestampMixin, Base):
    """Which user may act on which tenant, and with what role.

    Internal admins have no membership rows: their access comes from
    `user.is_internal_admin`.
    """

    __tablename__ = "membership"
    __table_args__ = (
        CheckConstraint("role IN ('owner','staff','viewer')", name="role_valid"),
        Index("uq_membership_user_tenant", "user_id", "tenant_id", unique=True),
        Index("ix_membership_tenant", "tenant_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)


class PasswordResetRequest(Base):
    """Requested password resets. Consumed by an internal admin.

    We do not email anything yet (no mail provider is configured), so the
    token is surfaced to an internal admin instead of silently disappearing.
    """

    __tablename__ = "password_reset_request"
    __table_args__ = (Index("ix_password_reset_token_hash", "token_hash", unique=True),)

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
