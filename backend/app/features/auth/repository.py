"""Database repository for authentication, users, memberships, and tokens."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Sequence

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.auth.models import Membership, PasswordResetRequest, User
from app.models.tenant import RefreshToken, Tenant


class AuthRepository:
    """Encapsulates all database queries and writes for the auth domain."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -------------------------------------------------------------------------
    # User queries
    # -------------------------------------------------------------------------

    async def get_user_by_email(self, email: str) -> User | None:
        stmt = select(User).where(func.lower(User.email) == email.lower())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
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
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(password_hash=password_hash, failed_login_count=0, locked_until=None)
        )
        await self.session.execute(stmt)

    async def record_login_success(self, user: User) -> None:
        user.last_login_at = datetime.now(UTC)
        user.failed_login_count = 0
        user.locked_until = None

    async def record_login_failure(
        self, user: User, max_attempts: int = 5, lockout_minutes: int = 15
    ) -> None:
        user.failed_login_count += 1
        if user.failed_login_count >= max_attempts:
            user.locked_until = datetime.now(UTC) + timedelta(minutes=lockout_minutes)

    # -------------------------------------------------------------------------
    # Membership queries
    # -------------------------------------------------------------------------

    async def get_membership(
        self, user_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> Membership | None:
        stmt = select(Membership).where(
            Membership.user_id == user_id,
            Membership.tenant_id == tenant_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_memberships(
        self, user_id: uuid.UUID
    ) -> Sequence[tuple[uuid.UUID, str, str, str]]:
        """Returns list of (tenant_id, tenant_name, tenant_slug, role)."""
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
    # Refresh token queries
    # -------------------------------------------------------------------------

    async def get_refresh_token(self, token_hash: str) -> RefreshToken | None:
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
        row.revoked_at = datetime.now(UTC)

    async def revoke_family(self, family_id: uuid.UUID) -> None:
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        await self.session.execute(stmt)

    async def revoke_all_user_tokens(self, user_id: uuid.UUID) -> None:
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        await self.session.execute(stmt)

    # -------------------------------------------------------------------------
    # Password reset queries
    # -------------------------------------------------------------------------

    async def create_password_reset(
        self, user_id: uuid.UUID, token_hash: str, expires_at: datetime
    ) -> PasswordResetRequest:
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
        stmt = select(PasswordResetRequest).where(
            PasswordResetRequest.token_hash == token_hash
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
