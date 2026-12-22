"""Authentication Business Logic & Session Orchestration.

Architectural Standards & Security Rules:
------------------------------------------
1. Pure Business Logic:
   - This service orchestrates authentication, password checks, token rotation, and signups.
   - All database statements are delegated to `AuthRepository`. Zero raw SQL or ORM expressions here.
2. Security Defenses:
   - Timing Attack Defense: Uses `DUMMY_HASH` to burn constant Argon2id verification time
     even when an email does not exist, defeating account enumeration attacks.
   - Brute-Force Defense: Enforces rate-limiting via KV store and locks accounts after
     5 failed attempts for 15 minutes.
   - Token Replay Protection: Employs refresh token family tracking. If an already-revoked
     token is used, the entire token family is immediately revoked.
   - Password Storage: Uses Argon2id memory-hard hashes.
3. Universal Tenant Support:
   - Allows ANY business type to sign up. No hardcoded or restrictive vertical locks.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.errors import (
    AccountLocked,
    BadCredentials,
    Conflict,
    NotFound,
    RateLimited,
    Unauthorized,
    ValidationFailed,
)
from app.features.auth.models import Membership, User
from app.features.auth.repository import AuthRepository
from app.integrations.email import (
    render_password_reset_email,
    render_signup_otp_email,
    send_email,
)
from app.integrations.kv import KvStore
from app.integrations.passwords import hash_password, needs_rehash, verify_password
from app.models.tenant import RefreshToken, Tenant
from app.services.tokens import (
    AccessClaims,
    create_access_token,
    decode_token,
)

# Authentication policy constants
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15
LOGIN_WINDOW_SECONDS = 900

# Constant Argon2id hash used to prevent timing-based user enumeration.
# When a non-existent email is queried, we still run verify_password against this dummy hash
# so the response time is indistinguishable from a valid email with a wrong password.
DUMMY_HASH = hash_password(secrets.token_urlsafe(24))

DEFAULT_VERTICAL_PACK = "sales"
DEFAULT_BRAND_COLOR = "#2563EB"
_HEX_COLOUR = re.compile(r"\A#[0-9a-fA-F]{6}\Z")
_RESERVED_SLUGS = {"admin", "api", "v1", "health", "auth", "public", "system", "root"}


@dataclass(frozen=True)
class AuthResult:
    """Successful authentication payload containing access/refresh tokens and claims."""
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime
    claims: AccessClaims


def hash_refresh_token(token: str) -> str:
    """Generate SHA-256 digest of a refresh token for safe database persistence."""
    return hashlib.sha256(token.encode()).hexdigest()


def new_refresh_token() -> tuple[str, str, uuid.UUID]:
    """Generate a new cryptographic random refresh token.
    
    Returns:
        tuple[str, str, uuid.UUID]: (plaintext_token, sha256_hash, family_id)
    """
    token = secrets.token_urlsafe(32)
    return token, hash_refresh_token(token), uuid.uuid4()


def slugify_tenant_name(name: str) -> str:
    """Convert an arbitrary company name into a URL-safe lowercase slug."""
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
    """Validate hex colour format or fallback to default primary brand color."""
    if value is None:
        return DEFAULT_BRAND_COLOR
    candidate = value.strip()
    if not _HEX_COLOUR.match(candidate):
        raise ValidationFailed("brand color must be a hex value like #2563EB")
    return candidate.lower()


class AuthService:
    """Coordinates authentication, user sessions, credentials, and tenant onboarding."""

    def __init__(self, session: AsyncSession, repo: AuthRepository | None = None) -> None:
        self.session = session
        self.repo = repo or AuthRepository(session)

    # -------------------------------------------------------------------------
    # Rate Limiting & Failure Tracking (KV Cache)
    # -------------------------------------------------------------------------

    async def _recent_failure_count(self, kv: KvStore, email: str) -> int:
        value = await kv.get(f"login:fail:{email.lower()}")
        return int(value) if value else 0

    async def _record_failure(self, kv: KvStore, email: str) -> int:
        key = f"login:fail:{email.lower()}"
        return await kv.incr_with_ttl(key, LOGIN_WINDOW_SECONDS)

    async def _clear_failures(self, kv: KvStore, email: str) -> None:
        await kv.delete(f"login:fail:{email.lower()}")

    # -------------------------------------------------------------------------
    # Session Issuance
    # -------------------------------------------------------------------------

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
        """Issue access + refresh token pair and persist the refresh token row."""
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
            await self.repo.revoke_token(reuse_record)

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

    # -------------------------------------------------------------------------
    # Core Authentication Operations
    # -------------------------------------------------------------------------

    async def login(
        self,
        settings: Settings,
        kv: KvStore,
        email: str,
        password: str,
        user_agent: str | None = None,
        ip_hash: str | None = None,
    ) -> AuthResult:
        """Authenticate a user using email and password.
        
        Security Flow:
            1. Normalize email and query user via repository.
            2. If user does not exist: execute `verify_password(password, DUMMY_HASH)`
               to consume constant time and defeat timing-based user enumeration.
            3. Check account lockout (`locked_until`).
            4. Verify password with Argon2id.
            5. Rehash password if cost parameters have increased.
            6. Look up active tenant membership and issue token pair.
        """
        email = email.strip().lower()
        user = await self.repo.get_user_by_email(email)

        # Defense against user enumeration: constant time consumption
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

        # Login succeeded: clear failures and record timestamp
        await self._clear_failures(kv, email)
        await self.repo.record_login_success(user)

        # Upgrade hash if Argon2id parameters were tuned
        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)

        role: str | None = None
        tenant_id: uuid.UUID | None = None
        if not user.is_internal_admin:
            membership = await self.repo.get_primary_membership(user.id)
            if not membership:
                raise Unauthorized("this account has no tenant access")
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
        """Rotate a refresh token and issue a fresh access token.
        
        Security Flow:
            1. Query refresh token record by SHA-256 hash.
            2. If already revoked -> TOKEN REUSE DETECTED! Immediately revoke the
               entire token family to shut down any compromised session chain.
            3. Verify expiration and user active state.
            4. Revoke old token and issue new token in the same family.
        """
        token_hash = hash_refresh_token(presented_token)
        stored = await self.repo.get_refresh_token(token_hash)
        if stored is None:
            raise Unauthorized("refresh token is not recognised")

        if stored.revoked_at is not None:
            # Replay attack detection: revoke entire family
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
        """Switch active tenant context within an existing valid session.
        
        Ensures the user holds a valid membership in `new_tenant_id` before issuing a new token.
        """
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
        await self.repo.revoke_token(stored)

        return await self._issue_session(
            settings,
            user,
            new_tenant_id,
            role,
            user_agent,
            ip_hash,
            family_id=stored.family_id,
        )

    async def _provision_user_and_tenant(
        self,
        *,
        settings: Settings,
        email: str,
        password_hash: str,
        tenant_name: str,
        vertical_pack_slug: str | None = None,
        tenant_slug: str | None = None,
        brand_color: str | None = None,
        display_name: str | None = None,
        user_agent: str | None = None,
        ip_hash: str | None = None,
    ) -> AuthResult:
        """Create tenant workspace, owner user, membership, and issue session tokens."""
        existing = await self.repo.get_user_by_email(email)
        if existing is not None:
            raise Conflict("An account with this email already exists. Please log in instead.")

        slug = (tenant_slug or slugify_tenant_name(tenant_name)).strip().lower()
        if slug in _RESERVED_SLUGS:
            raise ValidationFailed(f"'{slug}' is a reserved name, please pick another")

        taken = await self.repo.get_tenant_by_slug(slug)
        if taken is not None:
            slug = f"{slug}-{secrets.token_hex(3)}"[:48]

        pack = (vertical_pack_slug or DEFAULT_VERTICAL_PACK).strip().lower()
        pack_def = await self.repo.get_vertical_pack_definition(pack)
        if not pack_def:
            pack = DEFAULT_VERTICAL_PACK
            pack_def = await self.repo.get_vertical_pack_definition(pack)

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

        tenant = await self.repo.create_tenant(
            slug=slug,
            name=name,
            vertical_pack_slug=pack,
            settings=tenant_settings,
        )
        user = await self.repo.create_user(
            email=email,
            password_hash=password_hash,
            display_name=(display_name or name)[:255],
        )
        await self.repo.create_membership(user.id, tenant.id, role="owner")
        await self.session.flush()

        return await self._issue_session(
            settings, user, tenant.id, "owner", user_agent, ip_hash, family_id=None
        )

    @staticmethod
    def _otp_storage_key(email: str) -> str:
        digest = hashlib.sha256(email.strip().lower().encode()).hexdigest()
        return f"otp:signup:{digest}"

    @staticmethod
    def _otp_cooldown_key(email: str) -> str:
        digest = hashlib.sha256(email.strip().lower().encode()).hexdigest()
        return f"otp:signup:cd:{digest}"

    @staticmethod
    def _hash_otp_code(settings: Settings, email: str, code: str) -> str:
        msg = f"{email.strip().lower()}:{code.strip()}".encode()
        return hmac.new(settings.jwt_secret.encode(), msg, hashlib.sha256).hexdigest()

    async def request_signup_otp(
        self,
        *,
        settings: Settings,
        kv: KvStore,
        email: str,
        password: str,
        tenant_name: str,
        vertical_pack_slug: str | None = None,
        tenant_slug: str | None = None,
        brand_color: str | None = None,
        display_name: str | None = None,
        accepted_terms: bool = False,
    ) -> dict[str, Any]:
        """Validate signup fields, send a 6-digit email OTP via Resend, and cache pending data."""
        if not settings.signup_enabled:
            raise NotFound("signup is not available")
        if not accepted_terms:
            raise ValidationFailed("you must accept the terms to create an account")
        if len(password) < settings.password_min_length:
            raise ValidationFailed(
                f"password must be at least {settings.password_min_length} characters"
            )

        clean_email = email.strip().lower()
        existing = await self.repo.get_user_by_email(clean_email)
        if existing is not None:
            raise Conflict("An account with this email already exists. Please log in instead.")

        slug = (tenant_slug or slugify_tenant_name(tenant_name)).strip().lower()
        if slug in _RESERVED_SLUGS:
            raise ValidationFailed(f"'{slug}' is a reserved name, please pick another")

        validated_colour = _brand_colour(brand_color)

        cd_key = self._otp_cooldown_key(clean_email)
        if await kv.get(cd_key):
            raise RateLimited(
                f"Please wait {settings.otp_resend_cooldown_seconds} seconds before requesting another code.",
                headers={"Retry-After": str(settings.otp_resend_cooldown_seconds)},
            )

        code = f"{secrets.randbelow(900000) + 100000}"
        pending_payload = {
            "email": clean_email,
            "code_hash": self._hash_otp_code(settings, clean_email, code),
            "password_hash": hash_password(password),
            "tenant_name": tenant_name.strip(),
            "tenant_slug": tenant_slug,
            "vertical_pack_slug": vertical_pack_slug,
            "brand_color": validated_colour,
            "display_name": display_name,
            "attempts": 0,
        }

        ttl_seconds = max(120, int(settings.otp_ttl_seconds))
        ttl_minutes = max(1, ttl_seconds // 60)
        subject, html_body, text_body = render_signup_otp_email(
            code=code,
            recipient_email=clean_email,
            ttl_minutes=ttl_minutes,
        )
        await send_email(
            api_key=settings.resend_key,
            from_email=settings.resend_from_email,
            to_email=clean_email,
            subject=subject,
            html_body=html_body,
            text_body=text_body,
        )

        otp_key = self._otp_storage_key(clean_email)
        await kv.set(otp_key, json.dumps(pending_payload), ttl_seconds=ttl_seconds)
        await kv.set(cd_key, "1", ttl_seconds=max(10, int(settings.otp_resend_cooldown_seconds)))

        return {
            "email": clean_email,
            "expires_in": ttl_seconds,
            "resend_in": int(settings.otp_resend_cooldown_seconds),
        }

    async def verify_signup_otp(
        self,
        *,
        settings: Settings,
        kv: KvStore,
        email: str,
        code: str,
        user_agent: str | None = None,
        ip_hash: str | None = None,
    ) -> AuthResult:
        """Verify the 6-digit OTP and create the verified user + workspace."""
        clean_email = email.strip().lower()
        clean_code = "".join(ch for ch in code if ch.isdigit())
        if len(clean_code) != 6:
            raise ValidationFailed("Enter the 6-digit verification code sent to your email.")

        otp_key = self._otp_storage_key(clean_email)
        raw_pending = await kv.get(otp_key)
        if not raw_pending:
            raise ValidationFailed("Verification code expired or not found. Please request a new code.")

        try:
            pending = json.loads(raw_pending)
        except Exception:
            await kv.delete(otp_key)
            raise ValidationFailed("Verification challenge is invalid. Please request a new code.")

        expected_hash = str(pending.get("code_hash") or "")
        presented_hash = self._hash_otp_code(settings, clean_email, clean_code)
        if not hmac.compare_digest(expected_hash, presented_hash):
            attempts = int(pending.get("attempts") or 0) + 1
            if attempts >= int(settings.otp_max_verify_attempts):
                await kv.delete(otp_key)
                raise RateLimited("Too many incorrect verification codes. Please request a new code.")
            pending["attempts"] = attempts
            await kv.set(otp_key, json.dumps(pending), ttl_seconds=max(120, int(settings.otp_ttl_seconds)))
            raise ValidationFailed("Incorrect verification code. Please check your email and try again.")

        await kv.delete(otp_key)
        await kv.delete(self._otp_cooldown_key(clean_email))

        return await self._provision_user_and_tenant(
            settings=settings,
            email=clean_email,
            password_hash=pending["password_hash"],
            tenant_name=pending["tenant_name"],
            vertical_pack_slug=pending.get("vertical_pack_slug"),
            tenant_slug=pending.get("tenant_slug"),
            brand_color=pending.get("brand_color"),
            display_name=pending.get("display_name"),
            user_agent=user_agent,
            ip_hash=ip_hash,
        )

    async def signup(
        self,
        settings: Settings,
        kv: KvStore,
        email: str,
        password: str,
        tenant_name: str,
        vertical_pack_slug: str | None = None,
        tenant_slug: str | None = None,
        brand_color: str | None = None,
        display_name: str | None = None,
        accepted_terms: bool = False,
        user_agent: str | None = None,
        ip_hash: str | None = None,
    ) -> AuthResult:
        """Onboard a new business tenant and create its primary owner user."""
        if not settings.signup_enabled:
            raise NotFound("signup is not available")
        if not accepted_terms:
            raise ValidationFailed("you must accept the terms to create an account")
        if len(password) < settings.password_min_length:
            raise ValidationFailed(
                f"password must be at least {settings.password_min_length} characters"
            )

        clean_email = email.strip().lower()
        return await self._provision_user_and_tenant(
            settings=settings,
            email=clean_email,
            password_hash=hash_password(password),
            tenant_name=tenant_name,
            vertical_pack_slug=vertical_pack_slug,
            tenant_slug=tenant_slug,
            brand_color=brand_color,
            display_name=display_name,
            user_agent=user_agent,
            ip_hash=ip_hash,
        )

    async def get_user(self, user_id: uuid.UUID) -> User:
        """Fetch a user by ID or raise NotFound."""
        user = await self.repo.get_user_by_id(user_id)
        if user is None:
            raise NotFound("user", str(user_id))
        return user

    async def change_password(
        self,
        user: User,
        current_password: str,
        new_password: str,
    ) -> None:
        """Verify current password, update password hash, and revoke all active sessions."""
        if not verify_password(current_password, user.password_hash):
            raise BadCredentials("current password is not correct")

        if len(new_password) < 8:
            raise ValidationFailed("password is too short")

        user.password_hash = hash_password(new_password)
        await self.repo.revoke_all_user_tokens(user.id)
        await self.session.flush()

    @staticmethod
    def _hash_reset_token(settings: Settings, raw_token: str) -> str:
        """HMAC-SHA256 digest (64 hex chars) keyed with JWT secret."""
        return hmac.new(
            settings.jwt_secret.encode(),
            raw_token.strip().encode(),
            hashlib.sha256,
        ).hexdigest()

    @staticmethod
    def _reset_cooldown_key(email: str) -> str:
        digest = hashlib.sha256(email.strip().lower().encode()).hexdigest()
        return f"pwdreset:cd:{digest}"

    async def request_password_reset(
        self,
        *,
        settings: Settings,
        kv: KvStore,
        email: str,
        frontend_origin: str | None = None,
    ) -> None:
        """Issue a single-use password reset link without leaking account existence."""
        clean_email = email.strip().lower()
        user = await self.repo.get_user_by_email(clean_email)

        # Constant-time defense when the email is absent or inactive
        if user is None or not user.is_active:
            verify_password("timing-pad", DUMMY_HASH)
            return

        cd_key = self._reset_cooldown_key(clean_email)
        if await kv.get(cd_key):
            # Quietly succeed to prevent email flooding & timing leaks
            return

        raw_token = secrets.token_urlsafe(32)
        token_hash = self._hash_reset_token(settings, raw_token)
        ttl_seconds = max(300, int(settings.password_reset_ttl_seconds))
        expires_at = datetime.now(UTC) + timedelta(seconds=ttl_seconds)

        await self.repo.invalidate_user_password_resets(user.id)
        await self.repo.create_password_reset(user.id, token_hash, expires_at)
        await self.session.flush()

        # Only honour request Origin when it matches an allowed admin origin (prevents Host/Origin poisoning)
        allowed_origins = {o.rstrip("/") for o in settings.cors_default_origins}
        clean_origin = (frontend_origin or "").rstrip("/")
        base_url = clean_origin if clean_origin in allowed_origins else settings.app_base_url.rstrip("/")
        reset_url = f"{base_url}/reset-password?token={raw_token}"

        subject, html_body, text_body = render_password_reset_email(
            reset_url=reset_url,
            recipient_email=clean_email,
            ttl_minutes=max(1, ttl_seconds // 60),
        )
        await send_email(
            api_key=settings.resend_key,
            from_email=settings.resend_from_email,
            to_email=clean_email,
            subject=subject,
            html_body=html_body,
            text_body=text_body,
        )
        await kv.set(cd_key, "1", ttl_seconds=max(10, int(settings.otp_resend_cooldown_seconds)))

    async def reset_password(
        self,
        *,
        settings: Settings,
        token: str,
        new_password: str,
    ) -> None:
        """Consume a valid single-use reset token, update password, and revoke active sessions."""
        if len(new_password) < settings.password_min_length:
            raise ValidationFailed(
                f"password must be at least {settings.password_min_length} characters"
            )

        clean_token = token.strip()
        if not clean_token:
            raise ValidationFailed("Reset link is invalid or has expired.")

        token_hash = self._hash_reset_token(settings, clean_token)
        req = await self.repo.get_password_reset(token_hash)
        if req is None or req.used_at is not None or req.expires_at <= datetime.now(UTC):
            raise ValidationFailed("Reset link is invalid or has expired.")

        user = await self.repo.get_user_by_id(req.user_id)
        if user is None or not user.is_active:
            raise ValidationFailed("Reset link is invalid or has expired.")

        await self.repo.mark_password_reset_used(req)
        await self.repo.update_password(user.id, hash_password(new_password))
        await self.repo.revoke_all_user_tokens(user.id)
        await self.session.flush()

    async def logout(self, presented_token: str) -> None:
        """Revoke a refresh token on user logout."""
        token_hash = hash_refresh_token(presented_token)
        stored = await self.repo.get_refresh_token(token_hash)
        if stored is not None and stored.revoked_at is None:
            await self.repo.revoke_token(stored)
            await self.session.flush()


# Standalone function aliases to preserve drop-in compatibility across legacy call sites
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


async def switch_tenant(
    settings: Settings,
    session: AsyncSession,
    presented_token: str,
    new_tenant_id: uuid.UUID,
    user_agent: str | None = None,
    ip_hash: str | None = None,
) -> AuthResult:
    service = AuthService(session)
    return await service.switch_tenant(settings, presented_token, new_tenant_id, user_agent, ip_hash)


async def signup(
    settings: Settings,
    session: AsyncSession,
    kv: KvStore,
    email: str,
    password: str,
    tenant_name: str,
    vertical_pack_slug: str | None = None,
    tenant_slug: str | None = None,
    brand_color: str | None = None,
    display_name: str | None = None,
    accepted_terms: bool = False,
    user_agent: str | None = None,
    ip_hash: str | None = None,
) -> AuthResult:
    service = AuthService(session)
    return await service.signup(
        settings,
        kv,
        email,
        password,
        tenant_name,
        vertical_pack_slug=vertical_pack_slug,
        tenant_slug=tenant_slug,
        brand_color=brand_color,
        display_name=display_name,
        accepted_terms=accepted_terms,
        user_agent=user_agent,
        ip_hash=ip_hash,
    )


__all__ = [
    "AuthResult",
    "AuthService",
    "login",
    "refresh",
    "signup",
    "switch_tenant",
]
