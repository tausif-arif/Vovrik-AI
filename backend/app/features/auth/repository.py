"""Database Repository for Authentication, Users, Memberships, Tenants, and Tokens.

Design & Architectural Standard:
---------------------------------
1. Pure Data Layer:
   - This repository ONLY performs database operations (SQLAlchemy statements).
   - Zero business rules, HTTP logic, or JSON serialization live here.
2. Security & Optimizations:
   - All queries use parameter-bound expressions (`stmt = select(...)`) to eliminate SQL injection risks.
   - Case-insensitive lookups on email using `func.lower(...)` matching the database functional index.
   - Atomic token revoking via bulk `update()` expressions.
   - RLS management is cleanly handled when querying global config tables like `VerticalPack`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Sequence

from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.rls import BYPASS_SETTING, clear_bypass_rls, set_bypass_rls
from app.features.auth.models import Membership, PasswordResetRequest, User
from app.models.config_tables import VerticalPack
from app.models.tenant import RefreshToken, Tenant


class AuthRepository:
    """Encapsulates all database queries and writes for users, memberships, and authentication tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -------------------------------------------------------------------------
    # User Queries & Mutations
    # -------------------------------------------------------------------------

    async def get_user_by_email(self, email: str) -> User | None:
        """Find a user by email address (case-insensitive, trimmed).
        
        Uses indexed `LOWER(email)` comparison in Postgres to prevent duplicates like
        `user@example.com` vs `User@Example.COM`.
        """
        stmt = select(User).where(func.lower(User.email) == email.lower().strip())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
        """Look up a user by primary key UUID."""
        stmt = select(User).where(User.id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_user(
        self,
        email: str,
        password_hash: str,
        display_name: str,
        is_internal_admin: bool = False,
    ) -> User:
        """Persist a newly registered user record.
        
        Args:
            email: Verified/sanitized email.
            password_hash: Argon2id password hash.
            display_name: Human readable name.
            is_internal_admin: Platform-wide admin flag.
            
        Returns:
            The created and flushed User entity.
        """
        user = User(
            id=uuid.uuid4(),
            email=email.strip().lower(),
            password_hash=password_hash,
            display_name=display_name.strip(),
            is_internal_admin=is_internal_admin,
            is_active=True,
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def update_password(self, user_id: uuid.UUID, password_hash: str) -> None:
        """Update user password hash and reset lockout counters atomically."""
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(
                password_hash=password_hash,
                failed_login_count=0,
                locked_until=None,
            )
        )
        await self.session.execute(stmt)

    async def record_login_success(self, user: User) -> None:
        """Clear failed attempts and update `last_login_at` timestamp on successful auth."""
        user.last_login_at = datetime.now(UTC)
        user.failed_login_count = 0
        user.locked_until = None

    async def record_login_failure(
        self, user: User, max_attempts: int = 5, lockout_minutes: int = 15
    ) -> None:
        """Increment failed attempts counter and lock account if threshold is reached.
        
        Defense against brute-force attacks: after `max_attempts`, locks account for `lockout_minutes`.
        """
        user.failed_login_count += 1
        if user.failed_login_count >= max_attempts:
            user.locked_until = datetime.now(UTC) + timedelta(minutes=lockout_minutes)

    # -------------------------------------------------------------------------
    # Tenant Membership Queries & Mutations
    # -------------------------------------------------------------------------

    async def get_membership(
        self, user_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> Membership | None:
        """Find the membership record linking a user to a specific tenant."""
        stmt = select(Membership).where(
            Membership.user_id == user_id,
            Membership.tenant_id == tenant_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_primary_membership(self, user_id: uuid.UUID) -> Membership | None:
        """Fetch the user's most recently assigned tenant membership."""
        stmt = (
            select(Membership)
            .where(Membership.user_id == user_id)
            .order_by(Membership.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_memberships(
        self, user_id: uuid.UUID
    ) -> Sequence[tuple[uuid.UUID, str, str, str]]:
        """Retrieve all active tenant memberships for a user.
        
        Returns:
            List of tuples: (tenant_id, tenant_name, tenant_slug, user_role)
        """
        stmt = (
            select(Tenant.id, Tenant.name, Tenant.slug, Membership.role)
            .join(Membership, Membership.tenant_id == Tenant.id)
            .where(Membership.user_id == user_id)
            .order_by(Tenant.name)
        )
        result = await self.session.execute(stmt)
        return result.all()

    async def create_membership(
        self, user_id: uuid.UUID, tenant_id: uuid.UUID, role: str
    ) -> Membership:
        """Grant a user access to a tenant with a given role ('owner', 'admin', 'member')."""
        membership = Membership(
            id=uuid.uuid4(),
            user_id=user_id,
            tenant_id=tenant_id,
            role=role,
        )
        self.session.add(membership)
        await self.session.flush()
        return membership

    # -------------------------------------------------------------------------
    # Tenant Queries & Provisioning
    # -------------------------------------------------------------------------

    async def get_tenant_by_slug(self, slug: str) -> Tenant | None:
        """Check if a tenant slug already exists in the system."""
        stmt = select(Tenant).where(Tenant.slug == slug.strip().lower())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_tenant(
        self,
        slug: str,
        name: str,
        vertical_pack_slug: str,
        settings: dict[str, Any],
    ) -> Tenant:
        """Create and flush a new business tenant workspace."""
        tenant = Tenant(
            id=uuid.uuid4(),
            slug=slug.strip().lower(),
            name=name.strip(),
            vertical_pack_slug=vertical_pack_slug,
            status="active",
            settings=settings,
        )
        self.session.add(tenant)
        await self.session.flush()
        return tenant

    async def get_vertical_pack_definition(self, slug: str) -> dict[str, Any]:
        """Fetch vertical pack JSON definition under temporary RLS bypass.
        
        Config tables (`vertical_pack`) are global and not scoped to any single tenant.
        """
        previous = str(
            await self.session.scalar(select(func.current_setting(BYPASS_SETTING, True)))
        )
        if previous != "on":
            await set_bypass_rls(self.session)
        try:
            stmt = select(VerticalPack.definition).where(VerticalPack.slug == slug)
            result = await self.session.execute(stmt)
            row = result.scalar_one_or_none()
            return row or {}
        except SQLAlchemyError:
            await self.session.rollback()
            return {}
        finally:
            if previous != "on":
                await clear_bypass_rls(self.session)

    # -------------------------------------------------------------------------
    # Refresh Token Queries & Session Rotation
    # -------------------------------------------------------------------------

    async def get_refresh_token(self, token_hash: str) -> RefreshToken | None:
        """Lookup a refresh token record by its SHA-256 digest."""
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_refresh_token(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID | None,
        token_hash: str,
        family_id: uuid.UUID,
        expires_at: datetime,
        user_agent: str | None = None,
        ip_hash: str | None = None,
    ) -> RefreshToken:
        """Insert a newly issued refresh token row linked to a token family."""
        row = RefreshToken(
            id=uuid.uuid4(),
            user_id=user_id,
            tenant_id=tenant_id,
            token_hash=token_hash,
            family_id=family_id,
            expires_at=expires_at,
            user_agent=user_agent,
            ip_hash=ip_hash,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def revoke_token(self, row: RefreshToken) -> None:
        """Mark a single refresh token as revoked."""
        row.revoked_at = datetime.now(UTC)

    async def revoke_family(self, family_id: uuid.UUID) -> None:
        """Revoke all tokens in a family when reuse of a revoked token is detected."""
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        await self.session.execute(stmt)

    async def revoke_all_user_tokens(self, user_id: uuid.UUID) -> None:
        """Invalidate all active sessions for a user (e.g. after password change)."""
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        await self.session.execute(stmt)

    # -------------------------------------------------------------------------
    # Password Reset Queries
    # -------------------------------------------------------------------------

    async def create_password_reset(
        self, user_id: uuid.UUID, token_hash: str, expires_at: datetime
    ) -> PasswordResetRequest:
        """Record a password reset request."""
        req = PasswordResetRequest(
            id=uuid.uuid4(),
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.session.add(req)
        await self.session.flush()
        return req

    async def get_password_reset(self, token_hash: str) -> PasswordResetRequest | None:
        """Lookup a password reset request by token digest."""
        stmt = select(PasswordResetRequest).where(
            PasswordResetRequest.token_hash == token_hash
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def invalidate_user_password_resets(self, user_id: uuid.UUID) -> None:
        """Invalidate any prior unused password reset tokens for this user."""
        stmt = (
            update(PasswordResetRequest)
            .where(
                PasswordResetRequest.user_id == user_id,
                PasswordResetRequest.used_at.is_(None),
            )
            .values(used_at=datetime.now(UTC))
        )
        await self.session.execute(stmt)

    async def mark_password_reset_used(self, req: PasswordResetRequest) -> None:
        """Mark a single password reset token as consumed."""
        req.used_at = datetime.now(UTC)
