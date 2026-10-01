"""Tenants, origin allowlist, API keys and refresh tokens.

Models declare no schema on purpose: the schema comes from `DB_SCHEMA` via
`search_path`, so the same code runs in dev, staging and production without
edits. See docs/06-data-model-notes.md 6.4.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    ARRAY,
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Tenant(TimestampMixin, Base):
    __tablename__ = "tenant"
    __table_args__ = (
        CheckConstraint(
            "status IN ('onboarding','active','paused','archived')", name="status_valid"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    slug: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    vertical_pack_slug: Mapped[str] = mapped_column(
            String(64),
            ForeignKey("vertical_pack.slug"),
            nullable=False,
        )
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="active")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, server_default="Asia/Kolkata")
    default_locale: Mapped[str] = mapped_column(String(8), nullable=False, server_default="en")
    supported_locales: Mapped[list[str]] = mapped_column(
        ARRAY(String(8)),
        nullable=False,
        server_default=text("ARRAY['en','hi']"),
        default=["en", "hi"],
    )

    # Checked in the gateway on every widget request.
    kill_switch: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    chat_retention_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="90")

    # High ceilings: these protect the platform, they are not business gating.
    rate_limit_per_ip_per_min: Mapped[int] = mapped_column(
            Integer,
            nullable=False,
            server_default="60",
        )
    rate_limit_per_session_per_min: Mapped[int] = mapped_column(
            Integer,
            nullable=False,
            server_default="30",
        )
    daily_token_budget: Mapped[int] = mapped_column(
            Integer,
            nullable=False,
            server_default="20000000",
        )
    monthly_conversation_quota: Mapped[int] = mapped_column(
            Integer,
            nullable=False,
            server_default="1000000",
        )
    max_agent_steps: Mapped[int] = mapped_column(Integer, nullable=False, server_default="6")

    # Branding, tone, working hours, contacts, chip overrides.
    settings: Mapped[dict[str, Any]] = mapped_column(
            JSONB,
            nullable=False,
            server_default="{}",
            default=dict,
        )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    domains: Mapped[list[TenantDomain]] = relationship(
        back_populates="tenant", cascade="all, delete-orphan"
    )


class TenantDomain(Base):
    """Exact origin allowlist. Wildcards are opt-in and never implicit."""

    __tablename__ = "tenant_domain"
    __table_args__ = (UniqueConstraint("tenant_id", "origin"),)

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False, index=True
    )
    origin: Mapped[str] = mapped_column(Text, nullable=False)
    is_widget_origin: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    is_admin_origin: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    allow_wildcard: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )

    tenant: Mapped[Tenant] = relationship(back_populates="domains")


class ApiKey(Base):
    """Public widget key (not a secret) and server keys (secret).

    Only the prefix is stored in the clear, so a human can identify a key.
    Verification looks up by prefix, then compares an HMAC of the secret.
    """

    __tablename__ = "api_key"
    __table_args__ = (
        CheckConstraint("key_type IN ('widget_public','server')", name="key_type_valid"),
        UniqueConstraint("key_prefix"),
        Index("ix_api_key_prefix_active", "key_prefix", postgresql_where="is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), nullable=False
    )
    key_type: Mapped[str] = mapped_column(String(16), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(32), nullable=False)
    secret_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    scopes: Mapped[list[str]] = mapped_column(
            ARRAY(String(64)),
            nullable=False,
            server_default=text("'{}'"),
            default=list,
        )
    label: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RefreshToken(Base):
    """Rotating refresh token. `family_id` detects replay of a spent token.

    tenant_id is nullable because internal admins are not scoped to a tenant.
    """

    __tablename__ = "refresh_token"
    __table_args__ = (UniqueConstraint("token_hash"), Index("ix_refresh_token_family", "family_id"))

    id: Mapped[uuid.UUID] = mapped_column(
            UUID(as_uuid=True),
            primary_key=True,
            server_default=func.gen_random_uuid(),
        )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE")
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    family_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    user_agent: Mapped[str | None] = mapped_column(Text)
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
