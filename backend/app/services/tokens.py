"""Access tokens: signing, verifying, and the claims they carry.

Design notes:

- HS256 with a shared secret, not RS256. Nothing here needs a third party to
  verify our tokens, so a public key buys nothing. It does mean every process
  needs the secret, which is the same requirement as the database password and
  the API key pepper.
- `sub` is the user id, `tid` the tenant, `rol` the role, `adm` marks our staff.
  Short claim names: these land in a header on every admin request.
- `typ` distinguishes an access token from a refresh token, so a refresh token
  can never be replayed as an access token even if both live in the same
  storage.
- Verification requires `exp`, `iat`, `nbf`, `iss`, `sub` and `typ`, and checks
  `typ` against the expected type. Requiring rather than merely validating matters:
  PyJWT validates `iss` and `nbf` only when they are present, so a token minted
  elsewhere without them would otherwise be accepted.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt

from app.config import Settings

ALGORITHM = "HS256"
ISSUER = "smart-agent"
TokenType = Literal["access", "refresh"]


@dataclass(frozen=True)
class AccessClaims:
    user_id: uuid.UUID
    tenant_id: uuid.UUID | None
    role: str | None
    is_internal_admin: bool
    email: str


class TokenError(Exception):
    """Any reason a presented token is not usable."""


def create_access_token(
    settings: Settings,
    user_id: uuid.UUID,
    email: str,
    tenant_id: uuid.UUID | None,
    role: str | None,
    is_internal_admin: bool,
) -> tuple[str, datetime]:
    """Return (token, expires_at)."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.access_token_ttl_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "email": email,
        "tid": str(tenant_id) if tenant_id else None,
        "rol": role,
        "adm": is_internal_admin,
        "typ": "access",
        "iss": ISSUER,
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)
    return token, expires_at


def decode_token(settings: Settings, token: str, expected_type: TokenType) -> dict[str, Any]:
    """Decode and validate, or raise TokenError.

    `algorithms=[ALGORITHM]` is not optional: it is what stops a token with
    `"alg": "none"`, or an RS256 token signed with our secret, from being
    accepted.
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            options={"require": ["exp", "iat", "nbf", "iss", "sub", "typ"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("token invalid") from exc

    if payload.get("typ") != expected_type:
        raise TokenError(f"expected a {expected_type} token")
    return payload


def access_claims_from_payload(payload: dict[str, Any]) -> AccessClaims:
    try:
        return AccessClaims(
            user_id=uuid.UUID(payload["sub"]),
            email=payload.get("email", ""),
            tenant_id=uuid.UUID(payload["tid"]) if payload.get("tid") else None,
            role=payload.get("rol"),
            is_internal_admin=bool(payload.get("adm", False)),
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise TokenError("malformed claims") from exc
