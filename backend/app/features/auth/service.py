"""Authentication business logic and session orchestration."""

from __future__ import annotations

import hashlib
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.rls import BYPASS_SETTING, clear_bypass_rls, set_bypass_rls
from app.errors import (
    AccountLocked,
    BadCredentials,
    Conflict,
    NotFound,
    Unauthorized,
    ValidationFailed,
)
from app.features.auth.models import Membership, User
from app.features.auth.repository import AuthRepository
from app.integrations.kv import KvStore
from app.integrations.passwords import hash_password, needs_rehash, verify_password
from app.models.config_tables import VerticalPack
from app.models.tenant import RefreshToken, Tenant
from app.services.tokens import (
    AccessClaims,
    create_access_token,
    decode_token,
)

MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15
LOGIN_WINDOW_SECONDS = 900

# A real Argon2id hash of a value nobody knows, used to prevent user enumeration timing attacks.
DUMMY_HASH = hash_password(secrets.token_urlsafe(24))

DEFAULT_VERTICAL_PACK = "sales"
DEFAULT_BRAND_COLOR = "#2563EB"
_HEX_COLOUR = re.compile(r"\A#[0-9a-fA-F]{6}\Z")
_RESERVED_SLUGS = {"admin", "api", "v1", "health", "auth", "public", "system", "root"}


@dataclass(frozen=True)
class AuthResult:
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime
    claims: AccessClaims


def hash_refresh_token(token: str) -> str:
    """SHA-256 for fast server-generated token hashing."""
    return hashlib.sha256(token.encode()).hexdigest()


def new_refresh_token() -> tuple[str, str, uuid.UUID]:
    """Return (plaintext, sha256 hash, family_id)."""
    token = secrets.token_urlsafe(32)
    return token, hash_refresh_token(token), uuid.uuid4()


def slugify_tenant_name(name: str) -> str:
    """Turn a company name into a URL-safe slug."""
    lowered = name.lower().strip()
    slug = "".join(char if char.isalnum() else "-" for char in lowered)
    slug = "-".join(part for part in slug.split("-") if part)
    slug = slug[:48].strip("-")
    if not slug:
        slug = f"tenant-{hashlib.sha256(name.encode()).hexdigest()[:8]}"
    if slug[0].isdigit():
        slug = f"t-{slug}"[:48]
    return slug


def _brand_colour(value: str | None) -> str:
    """Validate hex colour format or fallback to default."""
    if value is None:
        return DEFAULT_BRAND_COLOR
    candidate = value.strip()
    if not _HEX_COLOUR.match(candidate):
        raise ValidationFailed("brand color must be a hex value like #2563EB")
    return candidate.lower()


class AuthService:
    """Coordinates authentication, user sessions, and credentials."""

    def __init__(self, session: AsyncSession, repo: AuthRepository | None = None) -> None:
        self.session = session
        self.repo = repo or AuthRepository(session)

    async def _recent_failure_count(self, kv: KvStore, email: str) -> int:
        value = await kv.get(f"login:fail:{email.lower()}")
        return int(value) if value else 0

    async def _record_failure(self, kv: KvStore, email: str) -> int:
        key = f"login:fail:{email.lower()}"
        return await kv.incr_with_ttl(key, LOGIN_WINDOW_SECONDS)

    async def _clear_failures(self, kv: KvStore, email: str) -> None:
        await kv.delete(f"login:fail:{email.lower()}")

    async def _issue_session(
        self,
        settings: Settings,
        user: User,
        tenant_id: uuid.UUID | None,
        role: str | None,
        user_agent: str | None,
        ip_hash: str | None,
        family_id: uuid.UUID | None,
        reuse_record: RefreshToken | None = None,
    ) -> AuthResult:
        now = datetime.now(UTC)
        expires_at = now + timedelta(days=settings.refresh_token_ttl_days)

        access_token, access_expires_at = create_access_token(
            settings,
            user_id=user.id,
            email=user.email,
            tenant_id=tenant_id,
            role=role,
            is_internal_admin=user.is_internal_admin,
        )

        plaintext, token_hash, new_family = new_refresh_token()
        family = family_id or new_family

        if reuse_record is not None:
            reuse_record.revoked_at = now

        await self.repo.create_refresh_token(
            user_id=user.id,
            tenant_id=tenant_id,
            token_hash=token_hash,
            family_id=family,
            expires_at=expires_at,
            user_agent=user_agent,
            ip_hash=ip_hash,
        )

        return AuthResult(
            access_token=access_token,
            access_expires_at=access_expires_at,
            refresh_token=plaintext,
            refresh_expires_at=expires_at,
            claims=AccessClaims(
                user_id=user.id,
                tenant_id=tenant_id,
                role=role,
                is_internal_admin=user.is_internal_admin,
                email=user.email,
            ),
        )

    async def login(
        self,
        settings: Settings,
        kv: KvStore,
        email: str,
        password: str,
        user_agent: str | None = None,
        ip_hash: str | None = None,
    ) -> AuthResult:
        email = email.strip().lower()
        user = await self.repo.get_user_by_email(email)

        if user is None:
            verify_password(password, DUMMY_HASH)
            raise BadCredentials("email or password is incorrect")

        if user.locked_until is not None and user.locked_until > datetime.now(UTC):
            raise AccountLocked("account is temporarily locked")

        if not user.is_active:
            raise Unauthorized("account is disabled")

        if not verify_password(password, user.password_hash):
            failures = await self._record_failure(kv, email)
            if failures >= MAX_FAILED_LOGINS:
                await self.repo.record_login_failure(user, MAX_FAILED_LOGINS, LOCKOUT_MINUTES)
                await self.session.flush()
                await self._clear_failures(kv, email)
            else:
                await self.session.flush()
            raise BadCredentials("email or password is incorrect")

        await self._clear_failures(kv, email)
        await self.repo.record_login_success(user)

        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)

        role: str | None = None
        tenant_id: uuid.UUID | None = None
        if not user.is_internal_admin:
            memberships = (
                await self.session.execute(
                    select(Membership)
                    .where(Membership.user_id == user.id)
                    .order_by(Membership.created_at.desc())
                )
            ).scalars().all()
            if not memberships:
                raise Unauthorized("this account has no tenant access")
            membership = memberships[0]
            tenant_id = membership.tenant_id
            role = membership.role

        return await self._issue_session(
            settings, user, tenant_id, role, user_agent, ip_hash, family_id=None
        )

    async def refresh(
        self,
        settings: Settings,
        kv: KvStore,
        presented_token: str,
        user_agent: str | None = None,
        ip_hash: str | None = None,
    ) -> AuthResult:
        token_hash = hash_refresh_token(presented_token)
        stored = await self.repo.get_refresh_token(token_hash)
        if stored is None:
            raise Unauthorized("refresh token is not recognised")

        if stored.revoked_at is not None:
            # Token replay detected: revoke the entire family immediately!
            await self.repo.revoke_family(stored.family_id)
            raise Unauthorized("refresh token has already been used")

        if stored.expires_at <= datetime.now(UTC):
            raise Unauthorized("refresh token has expired")

        user = await self.repo.get_user_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise Unauthorized("account is not usable")

        role: str | None = None
        if stored.tenant_id is not None and not user.is_internal_admin:
            membership = await self.repo.get_membership(user.id, stored.tenant_id)
            if membership is None:
                await self.repo.revoke_family(stored.family_id)
                raise Unauthorized("membership no longer exists")
            role = membership.role

        return await self._issue_session(
            settings,
            user,
            stored.tenant_id,
            role,
            user_agent,
            ip_hash,
            family_id=stored.family_id,
            reuse_record=stored,
        )

    async def switch_tenant(
        self,
        settings: Settings,
        presented_token: str,
        new_tenant_id: uuid.UUID,
        user_agent: str | None = None,
        ip_hash: str | None = None,
    ) -> AuthResult:
        token_hash = hash_refresh_token(presented_token)
        stored = await self.repo.get_refresh_token(token_hash)
        if stored is None or stored.revoked_at is not None or stored.expires_at <= datetime.now(UTC):
            raise Unauthorized("invalid session")

        user = await self.repo.get_user_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise Unauthorized("account is not usable")

        membership = await self.repo.get_membership(user.id, new_tenant_id)
        if membership is None and not user.is_internal_admin:
            raise Unauthorized("membership no longer exists or access denied")

        role = membership.role if membership else None
        stored.revoked_at = datetime.now(UTC)

        return await self._issue_session(
            settings,
            user,
            new_tenant_id,
            role,
            user_agent,
            ip_hash,
            family_id=stored.family_id,
        )

    async def logout(self, presented_token: str) -> None:
        token_hash = hash_refresh_token(presented_token)
        stored = await self.repo.get_refresh_token(token_hash)
        if stored is not None:
            await self.repo.revoke_token(stored)
            await self.session.flush()

    async def change_password(
        self, user: User, current_password: str, new_password: str
    ) -> None:
        if not verify_password(current_password, user.password_hash):
            raise BadCredentials("current password is incorrect")
        if len(new_password) < 12:
            raise BadCredentials("new password must be at least 12 characters")

        await self.repo.update_password(user.id, hash_password(new_password))
        await self.repo.revoke_all_user_tokens(user.id)

    async def get_user(self, user_id: uuid.UUID) -> User:
        user = await self.repo.get_user_by_id(user_id)
        if user is None:
            raise NotFound("user not found")
        return user

    async def signup(
        self,
        kv: KvStore,
        settings: Settings,
        *,
        email: str,
        password: str,
        tenant_name: str,
        tenant_slug: str | None = None,
        display_name: str | None = None,
        accepted_terms: bool = False,
        vertical_pack_slug: str | None = None,
        brand_color: str | None = None,
        user_agent: str | None = None,
        ip_hash: str | None = None,
    ) -> AuthResult:
        if not settings.signup_enabled:
            raise NotFound("signup is not available")
        if not accepted_terms:
            raise ValidationFailed("you must accept the terms to create an account")
        if len(password) < settings.password_min_length:
            raise ValidationFailed(
                f"password must be at least {settings.password_min_length} characters"
            )

        email = email.strip().lower()
        existing = await self.repo.get_user_by_email(email)
        if existing is not None:
            raise BadCredentials("email or password is incorrect")

        slug = (tenant_slug or slugify_tenant_name(tenant_name)).strip().lower()
        if slug in _RESERVED_SLUGS:
            raise ValidationFailed(f"'{slug}' is a reserved name, please pick another")
        taken = await self.session.execute(select(Tenant).where(Tenant.slug == slug))
        if taken.scalar_one_or_none() is not None:
            raise Conflict(f"the workspace name '{slug}' is already taken")

        # Any business can sign up. If they specify a custom business type, store it.
        # Fall back gracefully to the default pack for the database schema constraint.
        pack = (vertical_pack_slug or DEFAULT_VERTICAL_PACK).strip().lower()
        pack_def = await self._pack_definition(pack)
        if not pack_def:
            pack = DEFAULT_VERTICAL_PACK
            pack_def = await self._pack_definition(pack)

        starter_actions = pack_def.get("starter_actions") or [
            {"id": "call_us", "label": "Call us", "kind": "phone", "value": ""}
        ]
        name = tenant_name.strip()
        tenant_settings = {
            "business_name": name,
            "business_type": vertical_pack_slug or "general",
            "greeting": f"Hi! Ask {name} anything about our products and services.",
            "tone": "friendly and helpful",
            "languages": ["en"],
            "chips": [],
            "actions": starter_actions,
            "brand_color": _brand_colour(brand_color),
        }

        tenant = Tenant(
            id=uuid.uuid4(),
            slug=slug,
            name=name,
            vertical_pack_slug=pack,
            status="active",
            settings=tenant_settings,
        )
        self.session.add(tenant)
        await self.session.flush()

        user = await self.repo.create_user(
            email=email,
            password_hash=hash_password(password),
            display_name=(display_name or tenant_name.strip())[:255],
        )

        await self.repo.create_membership(user.id, tenant.id, role="owner")
        await self.session.flush()

        return await self._issue_session(
            settings, user, tenant.id, "owner", user_agent, ip_hash, family_id=None
        )

    async def _pack_definition(self, slug: str) -> dict[str, Any]:
        previous = str(
            await self.session.scalar(select(func.current_setting(BYPASS_SETTING, True)))
        )
        if previous != "on":
            await set_bypass_rls(self.session)
        try:
            row = (
                await self.session.execute(
                    select(VerticalPack.definition).where(VerticalPack.slug == slug)
                )
            ).scalar_one_or_none()
            return row or {}
        except SQLAlchemyError:
            await self.session.rollback()
            return {}
        finally:
            if previous != "on":
                await clear_bypass_rls(self.session)


# Standalone function aliases to preserve drop-in compatibility
async def login(
    settings: Settings,
    session: AsyncSession,
    kv: KvStore,
    email: str,
    password: str,
    user_agent: str | None = None,
    ip_hash: str | None = None,
) -> AuthResult:
    service = AuthService(session)
    return await service.login(settings, kv, email, password, user_agent, ip_hash)


async def refresh(
    settings: Settings,
    session: AsyncSession,
    kv: KvStore,
    presented_token: str,
    user_agent: str | None = None,
    ip_hash: str | None = None,
) -> AuthResult:
    service = AuthService(session)
    return await service.refresh(settings, kv, presented_token, user_agent, ip_hash)


async def logout(session: AsyncSession, presented_token: str) -> None:
    service = AuthService(session)
    await service.logout(presented_token)


async def change_password(
    session: AsyncSession, user: User, current_password: str, new_password: str
) -> None:
    service = AuthService(session)
    await service.change_password(user, current_password, new_password)


async def get_user(session: AsyncSession, user_id: uuid.UUID) -> User:
    service = AuthService(session)
    return await service.get_user(user_id)


async def signup(
    session: AsyncSession,
    kv: KvStore,
    settings: Settings,
    *,
    email: str,
    password: str,
    tenant_name: str,
    tenant_slug: str | None = None,
    display_name: str | None = None,
    accepted_terms: bool = False,
    vertical_pack_slug: str | None = None,
    brand_color: str | None = None,
    user_agent: str | None = None,
    ip_hash: str | None = None,
) -> AuthResult:
    service = AuthService(session)
    return await service.signup(
        kv,
        settings,
        email=email,
        password=password,
        tenant_name=tenant_name,
        tenant_slug=tenant_slug,
        display_name=display_name,
        accepted_terms=accepted_terms,
        vertical_pack_slug=vertical_pack_slug,
        brand_color=brand_color,
        user_agent=user_agent,
        ip_hash=ip_hash,
    )


async def current_claims(settings: Settings, access_token: str) -> AccessClaims:
    from app.services.tokens import access_claims_from_payload

    payload = decode_token(settings, access_token, "access")
    return access_claims_from_payload(payload)


__all__ = [
    "AuthResult",
    "AuthService",
    "DUMMY_HASH",
    "change_password",
    "current_claims",
    "get_user",
    "hash_refresh_token",
    "login",
    "logout",
    "new_refresh_token",
    "refresh",
    "signup",
    "slugify_tenant_name",
]
