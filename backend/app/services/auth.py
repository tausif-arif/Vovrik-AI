"""Admin login, refresh, logout.

Refresh tokens are stored as SHA-256 hashes and rotate on every use. Each
refresh token belongs to a `family_id`:

    login -> T1 (family F)
    refresh(T1) -> T1 revoked, T2 issued (family F)
    refresh(T2) -> T2 revoked, T3 issued (family F)
    refresh(T1) again -> T1 already revoked, so family F is compromised

A reused or replayed token revokes the entire family. That is the standard
OAuth token-rotation compromise response, and it is what turns "someone stole a
refresh token" from a silent 30-day breach into a detectable event.

Login is rate limited by email through the shared KvStore, so the lockout and
the attempt counter agree across processes without extra tables.
"""

from __future__ import annotations

import hashlib
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.rls import BYPASS_SETTING, clear_bypass_rls, set_bypass_rls
from app.errors import (
    AccountLocked,
    BadCredentials,
    Conflict,
    NotFound,
    TenantSelectionRequired,
    Unauthorized,
    ValidationFailed,
)
from app.integrations.kv import KvStore
from app.integrations.passwords import hash_password, needs_rehash, verify_password
from app.models.config_tables import VerticalPack
from app.models.identity import Membership, User
from app.models.tenant import Tenant
from app.services.tokens import AccessClaims, create_access_token, decode_token

MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15
LOGIN_WINDOW_SECONDS = 900


@dataclass(frozen=True)
class AuthResult:
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime
    claims: AccessClaims


def hash_refresh_token(token: str) -> str:
    """SHA-256, not Argon2.

    A refresh token is 32 bytes of server-generated randomness, so it has no
    guessable structure and does not need a memory-hard KDF. That matters
    because refresh is on the hot path for admin dashboards.
    """
    return hashlib.sha256(token.encode()).hexdigest()


def new_refresh_token() -> tuple[str, str, uuid.UUID]:
    """Return (plaintext, sha256 hash, family_id)."""
    token = secrets.token_urlsafe(32)
    return token, hash_refresh_token(token), uuid.uuid4()


async def _recent_failure_count(kv: KvStore, email: str) -> int:
    value = await kv.get(f"login:fail:{email.lower()}")
    return int(value) if value else 0


async def _record_failure(kv: KvStore, email: str) -> int:
    key = f"login:fail:{email.lower()}"
    count = await kv.incr_with_ttl(key, LOGIN_WINDOW_SECONDS)
    return count


async def _clear_failures(kv: KvStore, email: str) -> None:
    await kv.delete(f"login:fail:{email.lower()}")


async def login(
    settings: Settings,
    session: AsyncSession,
    kv: KvStore,
    email: str,
    password: str,
    tenant_id: uuid.UUID | None,
    user_agent: str | None = None,
    ip_hash: str | None = None,
) -> AuthResult:
    email = email.strip().lower()

    result = await session.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if user is None:
        # Verify against a throwaway hash anyway. Without this, "no such user"
        # returns in microseconds and "wrong password" returns in 100ms, which
        # is a working email-enumeration oracle.
        verify_password(password, DUMMY_HASH)
        raise BadCredentials("email or password is incorrect")

    if user.locked_until is not None and user.locked_until > datetime.now(UTC):
        raise AccountLocked("account is temporarily locked")

    if not user.is_active:
        raise Unauthorized("account is disabled")

    if not verify_password(password, user.password_hash):
        failures = await _record_failure(kv, email)
        if failures >= MAX_FAILED_LOGINS:
            user.locked_until = datetime.now(UTC) + timedelta(minutes=LOCKOUT_MINUTES)
            await session.flush()
            await _clear_failures(kv, email)
        else:
            await session.flush()
        raise BadCredentials("email or password is incorrect")

    await _clear_failures(kv, email)
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = datetime.now(UTC)

    # Opportunistic upgrade: our Argon2 parameters changed, this hash is stale.
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    role: str | None = None
    if not user.is_internal_admin:
        # The login form sends no tenant: a person types an email and a password, and
        # the dashboard is tenant-scoped. So when no tenant was requested we resolve
        # the user's own membership here. Previously the token was issued with
        # `tenant_id=None`, which produced a token that passed /auth/me but was
        # refused by every admin endpoint with "this token carries no tenant scope".
        if tenant_id is None:
            memberships = (
                await session.execute(
                    select(Membership)
                    .where(Membership.user_id == user.id)
                    .order_by(Membership.created_at)
                )
            ).scalars().all()
            if not memberships:
                raise Unauthorized("this account has no tenant access")
            if len(memberships) > 1:
                # A genuinely multi-tenant user must say which one, so the client can
                # show a picker. Guessing would silently land them in the wrong tenant's
                # data, which is worse than making them choose.
                raise TenantSelectionRequired(
                    [str(m.tenant_id) for m in memberships]
                )
            membership = memberships[0]
        else:
            membership = (
                await session.execute(
                    select(Membership).where(
                        Membership.user_id == user.id, Membership.tenant_id == tenant_id
                    )
                )
            ).scalar_one_or_none()
            if membership is None:
                # The user exists but does not belong to this tenant. Same error as
                # a bad password, so membership cannot be probed.
                raise BadCredentials("email or password is incorrect")
        tenant_id = membership.tenant_id
        role = membership.role

    return await _issue_session(
        settings, session, user, tenant_id, role, user_agent, ip_hash, family_id=None
    )


async def refresh(
    settings: Settings,
    session: AsyncSession,
    kv: KvStore,
    presented_token: str,
    user_agent: str | None = None,
    ip_hash: str | None = None,
) -> AuthResult:
    from app.models.tenant import RefreshToken  # local import keeps the module graph flat

    token_hash = hash_refresh_token(presented_token)
    result = await session.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    stored = result.scalar_one_or_none()
    if stored is None:
        raise Unauthorized("refresh token is not recognised")

    if stored.revoked_at is not None:
        # A revoked token being presented again means it leaked. Burn the whole
        # family: the attacker and the legitimate user both get logged out, and
        # the next real login re-establishes a clean family.
        await _revoke_family(session, stored.family_id)
        raise Unauthorized("refresh token has already been used")

    if stored.expires_at <= datetime.now(UTC):
        raise Unauthorized("refresh token has expired")

    user_result = await session.execute(select(User).where(User.id == stored.user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise Unauthorized("account is not usable")

    role: str | None = None
    if stored.tenant_id is not None and not user.is_internal_admin:
        membership = await session.execute(
            select(Membership).where(
                Membership.user_id == user.id, Membership.tenant_id == stored.tenant_id
            )
        )
        row = membership.scalar_one_or_none()
        if row is None:
            # Membership was revoked while tokens were live.
            await _revoke_family(session, stored.family_id)
            raise Unauthorized("membership no longer exists")
        role = row.role

    return await _issue_session(
        settings,
        session,
        user,
        stored.tenant_id,
        role,
        user_agent,
        ip_hash,
        family_id=stored.family_id,
        reuse_record=stored,
    )


async def logout(session: AsyncSession, presented_token: str) -> None:
    from app.models.tenant import RefreshToken

    result = await session.execute(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(presented_token)
        )
    )
    stored = result.scalar_one_or_none()
    if stored is None:
        # Logging out with a token we do not know is not an error; the caller's
        # intent (end the session) is satisfied either way.
        return
    stored.revoked_at = datetime.now(UTC)
    await session.flush()


async def _revoke_family(session: AsyncSession, family_id: uuid.UUID) -> None:
    from app.models.tenant import RefreshToken

    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    await session.flush()


async def _issue_session(
    settings: Settings,
    session: AsyncSession,
    user: User,
    tenant_id: uuid.UUID | None,
    role: str | None,
    user_agent: str | None,
    ip_hash: str | None,
    family_id: uuid.UUID | None,
    reuse_record: object | None = None,
) -> AuthResult:
    from app.models.tenant import RefreshToken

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
        # Rotation: the old row stays as a revoked marker, which is what makes
        # replay detectable later.
        reuse_record.revoked_at = now
        session.add(
            RefreshToken(
                user_id=user.id,
                tenant_id=tenant_id,
                token_hash=token_hash,
                family_id=family,
                user_agent=user_agent,
                ip_hash=ip_hash,
                expires_at=expires_at,
            )
        )
    else:
        session.add(
            RefreshToken(
                user_id=user.id,
                tenant_id=tenant_id,
                token_hash=token_hash,
                family_id=family,
                user_agent=user_agent,
                ip_hash=ip_hash,
                expires_at=expires_at,
            )
        )

    await session.flush()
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


async def current_claims(settings: Settings, access_token: str) -> AccessClaims:
    """Verify an access token. Every admin route depends on this."""
    from app.services.tokens import access_claims_from_payload

    payload = decode_token(settings, access_token, "access")
    return access_claims_from_payload(payload)


async def change_password(
    session: AsyncSession, user: User, current_password: str, new_password: str
) -> None:
    """Changing a password kills every other session.

    If someone's password was used to steal a session, revoking on change is
    the only thing that actually removes the attacker.
    """
    if not verify_password(current_password, user.password_hash):
        raise BadCredentials("current password is incorrect")
    if len(new_password) < 12:
        raise BadCredentials("new password must be at least 12 characters")

    user.password_hash = hash_password(new_password)
    await session.flush()
    await _revoke_all_for_user(session, user.id)


async def _revoke_all_for_user(session: AsyncSession, user_id: uuid.UUID) -> None:
    from app.models.tenant import RefreshToken

    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    await session.flush()


async def get_user(session: AsyncSession, user_id: uuid.UUID) -> User:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise NotFound("user not found")
    return user


# A real Argon2id hash of a value nobody knows, used only to keep the "unknown
# email" path as slow as the "wrong password" path.
DUMMY_HASH = hash_password(secrets.token_urlsafe(24))


# --- signup -----------------------------------------------------------------

# Fallback only. A client picks their industry at signup (app.md L22), and that choice
# decides the agent's guardrails, so it is a real input rather than a hidden default.
# `sales` is the fallback because it is the one pack that needs no industry context to
# be useful, and a signup must not fail over a missing optional choice.
DEFAULT_VERTICAL_PACK = "sales"

# The packs a new client may choose. Hardcoded rather than read from `vertical_pack` so
# the signup form can only offer templates that actually have a prompt layer loaded;
# accepting an arbitrary slug would create a tenant whose agent has no industry
# instructions at all.
SIGNUP_VERTICAL_PACKS = ("tourism", "steel", "medical", "sales")

# One brand colour for every new client. Chosen because it is the only value guaranteed
# to pass contrast on both the light dashboard canvas and the widget's dark launcher, so
# a brand colour can never make the client's own agent unreadable on day one.
DEFAULT_BRAND_COLOR = "#2563EB"

_HEX_COLOUR = re.compile(r"\A#[0-9a-fA-F]{6}\Z")


async def _pack_definition(session: AsyncSession, slug: str) -> dict[str, Any]:
    """A pack's definition blob, read with platform-level visibility.

    Pack rows are platform-level (`tenant_id IS NULL`), so the tenant-scoped role cannot
    see them. The existing bypass setting is respected rather than assumed: signup already
    runs with bypass on (that is how it creates a tenant that no scope can point at yet),
    and turning it *off* here would make the tenant insert that follows fail RLS.
    """
    previous = await _bypass_setting(session)
    if previous != "on":
        await set_bypass_rls(session)
    try:
        row = (
            await session.execute(
                select(VerticalPack.definition).where(VerticalPack.slug == slug)
            )
        ).scalar_one_or_none()
        return row or {}
    except SQLAlchemyError:
        # A missing pack must not fail signup. The account is still usable; it just has
        # no industry-specific starter actions.
        await session.rollback()
        return {}
    finally:
        if previous != "on":
            await clear_bypass_rls(session)


async def _bypass_setting(session: AsyncSession) -> str:
    """The current value of the bypass GUC on this connection."""
    # `current_setting(..., true)` yields NULL rather than erroring when the GUC has
    # never been set on this connection, which is the normal case for a fresh one.
    return str(await session.scalar(select(func.current_setting(BYPASS_SETTING, True))))


# Reserved, so a tenant can never take a slug that collides with a system route or
# reads as an internal identifier in a URL.
_RESERVED_SLUGS = {"admin", "api", "v1", "health", "auth", "public", "system", "root"}


def slugify_tenant_name(name: str) -> str:
    """Turn a company name into a URL-safe slug.

    Best effort on purpose: the result is a *suggestion*. Callers who care pass
    `tenant_slug` explicitly, and a collision is reported as a conflict rather than
    silently renamed, because silently renaming someone's chosen slug is worse than
    making them pick another.
    """
    lowered = name.lower().strip()
    slug = "".join(char if char.isalnum() else "-" for char in lowered)
    slug = "-".join(part for part in slug.split("-") if part)
    slug = slug[:48].strip("-")
    if not slug:
        # Nothing survived (an all-punctuation or non-Latin name). Fall back to a
        # stable hash so the tenant still gets a valid slug.
        slug = f"tenant-{hashlib.sha256(name.encode()).hexdigest()[:8]}"
    if slug[0].isdigit():
        slug = f"t-{slug}"[:48]
    return slug


def _brand_colour(value: str | None) -> str:
    """A validated hex colour, or the default.

    Rejected rather than sanitised: a value that is not `#rrggbb` is either a mistake or
    an attempt to inject markup into a `style` attribute, and guessing which means a
    client silently gets the wrong colour with no way to tell why.
    """
    if value is None:
        return DEFAULT_BRAND_COLOR
    candidate = value.strip()
    if not _HEX_COLOUR.match(candidate):
        raise ValidationFailed("brand color must be a hex value like #2563EB")
    return candidate.lower()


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
    """Create a tenant, its owner, and a session, in one transaction.

    Why all three at once: a signup that creates a user without a tenant leaves an
    account that can log in and do nothing, and one that creates a tenant without an
    owner leaves a workspace nobody administers. Neither is recoverable through the
    UI, so they are only ever written together and the caller's `session.commit()` is
    what makes them durable.

    The new user gets `owner` on the new tenant rather than `admin`, because at
    signup time they own it completely.
    """
    if not settings.signup_enabled:
        # 404 rather than 403: if signup is off it should look like this endpoint does
        # not exist, rather than advertise a feature that is switched off.
        raise NotFound("signup is not available")
    if not accepted_terms:
        raise ValidationFailed("you must accept the terms to create an account")
    if len(password) < settings.password_min_length:
        raise ValidationFailed(
            f"password must be at least {settings.password_min_length} characters"
        )

    email = email.strip().lower()
    existing = await session.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        # Deliberately the same message as a bad password on login. Anything more
        # specific turns signup into a way to enumerate which addresses have accounts.
        raise BadCredentials("email or password is incorrect")

    slug = (tenant_slug or slugify_tenant_name(tenant_name)).strip().lower()
    if slug in _RESERVED_SLUGS:
        raise ValidationFailed(f"'{slug}' is a reserved name, please pick another")
    taken = await session.execute(select(Tenant).where(Tenant.slug == slug))
    if taken.scalar_one_or_none() is not None:
        raise Conflict(f"the workspace name '{slug}' is already taken")

    pack = (vertical_pack_slug or DEFAULT_VERTICAL_PACK).strip().lower()
    if pack not in SIGNUP_VERTICAL_PACKS:
        # Refused rather than coerced to the default: silently putting a steel trader on
        # the generic sales guardrails is the kind of wrong-but-working that is much
        # harder to notice than an error.
        raise ValidationFailed(f"'{pack}' is not an available industry")

    # Starter settings, so the account is a working agent the moment it exists instead of
    # an empty shell needing the agency to configure it. Every field here is a
    # placeholder the client overwrites in the dashboard: the greeting names their
    # business and the tone is generic, but the contact actions come from the pack, which
    # is where the industry-specific behaviour lives.
    pack_def = await _pack_definition(session, pack)
    starter_actions = pack_def.get("starter_actions") or [
        {"id": "call_us", "label": "Call us", "kind": "phone", "value": ""}
    ]
    name = tenant_name.strip()
    # Named `tenant_settings`, not `settings`: the `settings` parameter is the app
    # config, and shadowing it turns `settings.refresh_token_ttl_days` into a dict lookup
    # that only fails once the whole tenant is already written.
    tenant_settings: dict[str, Any] = {
        "business_name": name,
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
    session.add(tenant)
    await session.flush()

    user = User(
        id=uuid.uuid4(),
        email=email,
        password_hash=hash_password(password),
        display_name=(display_name or tenant_name.strip())[:255],
    )
    session.add(user)
    await session.flush()

    session.add(Membership(user_id=user.id, tenant_id=tenant.id, role="owner"))
    await session.flush()

    return await _issue_session(
        settings, session, user, tenant.id, "owner", user_agent, ip_hash, family_id=None
    )
