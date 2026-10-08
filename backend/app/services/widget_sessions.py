"""Widget session tokens.

`POST /v1/widget/session` exchanges a widget public key for a short-lived
session JWT. The token carries `tid` (tenant) and `sid` (session id), which is
all the hot path needs: RLS scope, rate limit bucket, conversation lookup.

Why a JWT and not a database row: the widget calls this on every page load, so
the exchange should not be a write. Nothing here needs to be revocable
immediately — the worst case is a 30 minute stale session, which the tenant kill
switch and conversation retention already cover.

The visitor id is a salted hash of IP + user agent, not the raw values. We want
stable bucketing for rate limits and abuse patterns, not a stored IP address.
The salt is server-side, so the same visitor cannot be recognised across
tenants by hashing the address themselves.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from app.config import Settings
from app.errors import SessionExpired

ALGORITHM = "HS256"
ISSUER = "smart-agent-widget"


@dataclass(frozen=True)
class WidgetSession:
    session_id: uuid.UUID
    tenant_id: uuid.UUID
    visitor_id: str
    locale: str
    timezone: str

    @property
    def visitor_hash(self) -> str:
        """Alias for visitor_id for backward compatibility."""
        return self.visitor_id


def hash_visitor(ip: str | None, user_agent: str | None, salt: str) -> str:
    """Stable, non-reversible visitor fingerprint."""
    raw = f"{ip or ''}|{user_agent or ''}".encode()
    return hmac.new(salt.encode(), raw, hashlib.sha256).hexdigest()[:32]


def create_widget_token(
    settings: Settings,
    tenant_id: uuid.UUID,
    session_id: uuid.UUID,
    visitor_id: str,
) -> tuple[str, datetime]:
    """Return (token, expires_at)."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(seconds=settings.session_token_ttl_seconds)
    payload = {
        "tid": str(tenant_id),
        "sid": str(session_id),
        "vid": visitor_id,
        "typ": "widget_session",
        "iss": ISSUER,
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)
    return token, expires_at


def decode_widget_token(settings: Settings, token: str) -> WidgetSession:
    """Verify a session token or raise SessionExpired.

    `algorithms=[ALGORITHM]` prevents the `alg: none` and algorithm-confusion
    tricks; `typ` is checked so an admin access token cannot be replayed here.
    `iss` and `nbf` are required rather than just validated: PyJWT only checks a
    claim that is present, so a token minted elsewhere without them would slip
    through.
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            options={"require": ["exp", "iat", "nbf", "iss", "tid", "sid", "typ"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise SessionExpired("session token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise SessionExpired("session token is not valid") from exc

    if payload.get("typ") != "widget_session":
        raise SessionExpired("session token is not valid")

    try:
        return WidgetSession(
            session_id=uuid.UUID(payload["sid"]),
            tenant_id=uuid.UUID(payload["tid"]),
            visitor_id=payload.get("vid", ""),
            locale="en",
            timezone="UTC",
        )
    except (KeyError, ValueError) as exc:
        raise SessionExpired("session token is not valid") from exc


def new_session_id() -> uuid.UUID:
    return uuid.UUID(bytes=secrets.token_bytes(16))
