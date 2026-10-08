"""Platform Security Utilities: Password Hashing & JWT Token Management.

Architecture & Security Rationale:
----------------------------------
1. Password Security:
   - Uses Argon2id (memory-hard, resistant to GPU/ASIC cracking).
   - Plaintext passwords never enter log streams or database records.
   - Supports automatic password rehashing whenever security parameters are tuned.

2. Token Architecture:
   - Stateless JWT Access Tokens: Short-lived (default 15-60 mins), signed with HMAC-SHA256.
     Contains user ID, tenant ID, user role, and expiration.
   - Stateful Refresh Tokens: Long-lived (default 30 days), stored in the database.
     Stored only as SHA-256 digests (`token_hash`) so a database leak does not expose valid tokens.
   - Token Rotation & Reuse Detection: When a refresh token is used, it is revoked and a new one
     is issued in the same `family_id`. If an already-revoked refresh token is presented, the entire
     family is immediately revoked to stop token replay attacks.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt

from app.config import Settings
from app.integrations.passwords import hash_password, needs_rehash, verify_password

# JWT Standard algorithms and issuer identity
ALGORITHM = "HS256"
ISSUER = "smart-agent"
TokenType = Literal["access", "refresh"]


@dataclass(frozen=True)
class AccessClaims:
    """Parsed, strongly typed claims extracted from a verified JWT token."""
    user_id: uuid.UUID
    tenant_id: uuid.UUID | None
    role: str | None
    is_internal_admin: bool
    email: str


class TokenError(Exception):
    """Raised whenever a JWT token is expired, invalid, tampered with, or malformed."""


def hash_refresh_token(token: str) -> str:
    """Produce a SHA-256 cryptographic hex digest of a random refresh token string.
    
    Why:
        Storing plaintext refresh tokens in the database creates a major risk if the DB
        is ever dumped or leaked. By storing SHA-256 digests, a stolen database snapshot
        does not give attackers access to live session tokens.
    """
    return hashlib.sha256(token.encode()).hexdigest()


def create_access_token(
    settings: Settings,
    user_id: uuid.UUID,
    email: str,
    tenant_id: uuid.UUID | None,
    role: str | None,
    is_internal_admin: bool,
) -> tuple[str, datetime]:
    """Issue a signed JWT access token containing tenant & user claims.
    
    Args:
        settings: Application settings containing `jwt_secret` and TTL configuration.
        user_id: Primary user UUID.
        email: User email address for request logging & auditing.
        tenant_id: Active tenant UUID (None for internal admin platform scope).
        role: User role in the active tenant (e.g., 'owner', 'admin', 'member').
        is_internal_admin: Boolean flag granting platform-wide privileges.
        
    Returns:
        tuple[str, datetime]: (encoded_jwt_string, expiration_datetime_in_utc)
    """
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
    """Decode, cryptographically verify, and validate standard JWT claims.
    
    Security Checks:
        1. Verifies cryptographic signature using HMAC-SHA256 (`jwt_secret`).
        2. Validates token expiration (`exp`) and not-before (`nbf`) timestamps.
        3. Enforces `iss` (issuer) matches 'smart-agent'.
        4. Validates `typ` matches the expected token type (preventing refresh-as-access misuse).
        
    Raises:
        TokenError: If the token has expired, has an invalid signature, or wrong type.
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
        raise TokenError(f"expected a {expected_type} token, received '{payload.get('typ')}'")
        
    return payload


def access_claims_from_payload(payload: dict[str, Any]) -> AccessClaims:
    """Parse verified JWT payload dictionary into a type-safe `AccessClaims` dataclass."""
    try:
        return AccessClaims(
            user_id=uuid.UUID(payload["sub"]),
            email=payload.get("email", ""),
            tenant_id=uuid.UUID(payload["tid"]) if payload.get("tid") else None,
            role=payload.get("rol"),
            is_internal_admin=bool(payload.get("adm", False)),
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise TokenError("malformed claims in token payload") from exc


__all__ = [
    "AccessClaims",
    "TokenError",
    "access_claims_from_payload",
    "create_access_token",
    "decode_token",
    "hash_password",
    "hash_refresh_token",
    "needs_rehash",
    "verify_password",
]
