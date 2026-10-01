"""API key issuing and verification.

Format:

    sk_live_<prefix>_<secret>
     ^^^^^^ ^^^^^^^^ ^^^^^^^^^^^^^^^^^^^^^^^^
     env    10 chars  32 chars of entropy
     |      indexed   never stored
     only informational (no payments, no feature gating)

Two facts drive the design:

1. The prefix is indexed and stored in the clear, so finding the row is one
   indexed read. Verification then happens in process against a peppered hash.
2. The widget calls `POST /v1/public/session` on every page load. Argon2id is
   the right choice for a human password and the wrong choice here: at ~100ms
   per verify it would be a denial-of-service amplifier. So secrets use
   HMAC-SHA256 with a server-side pepper, which is constant time to compare and
   ~microseconds to compute. Passwords keep Argon2id (see app/integrations/passwords.py).

`sk_test_` behaves identically; the marker only keeps test keys from being
mistaken for live ones in logs.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import ApiKey

PREFIX_LENGTH = 10
SECRET_LENGTH = 32


class KeyFormatError(ValueError):
    """The presented key does not look like one of ours."""


@dataclass(frozen=True)
class IssuedKey:
    """Returned once, at creation time. The secret cannot be recovered later."""

    full_key: str
    key_id: uuid.UUID
    key_prefix: str


def hash_secret(secret: str, pepper: str) -> str:
    """Peppered HMAC. 64 hex characters, matching the column width."""
    digest = hmac.new(
        pepper.encode(), secret.encode(), hashlib.sha256
    ).hexdigest()
    return digest


# Underscore is the field separator, so it cannot appear inside either part.
# `token_urlsafe` includes it in its alphabet, which would produce a key that this
# module then refuses to parse -- an intermittently unbootstrappable tenant.
_PART_ALPHABET = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def _random_part(length: int) -> str:
    return "".join(secrets.choice(_PART_ALPHABET) for _ in range(length))


def generate_parts() -> tuple[str, str]:
    return _random_part(PREFIX_LENGTH), _random_part(SECRET_LENGTH)


def format_key(prefix: str, secret: str, is_production: bool) -> str:
    marker = "live" if is_production else "test"
    return f"sk_{marker}_{prefix}_{secret}"


def split_key(raw: str) -> tuple[str, str]:
    """Parse into (prefix, secret). Raises KeyFormatError on anything odd."""
    parts = raw.strip().split("_")
    if len(parts) != 4 or parts[0] != "sk" or parts[1] not in ("live", "test"):
        raise KeyFormatError("unrecognised key format")
    prefix, secret = parts[2], parts[3]
    if len(prefix) != PREFIX_LENGTH or len(secret) != SECRET_LENGTH:
        raise KeyFormatError("unrecognised key format")
    return prefix, secret


def build_api_key(
    tenant_id: uuid.UUID,
    key_type: str,
    scopes: list[str],
    label: str | None,
    pepper: str,
    is_production: bool,
) -> tuple[ApiKey, IssuedKey]:
    """Create an unsaved ApiKey row plus the plaintext key to show once.

    Returns the row so the caller adds it in their own session, and the plaintext
    because we cannot show it again.
    """
    prefix, secret = generate_parts()
    key = ApiKey(
        # Generated here rather than left to the column default: the caller needs
        # the id to log the issuance and to build the response, and a
        # `server_default` only materialises on INSERT.
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        key_type=key_type,
        key_prefix=prefix,
        secret_hash=hash_secret(secret, pepper),
        scopes=scopes,
        label=label,
        is_active=True,
        last_used_at=None,
    )
    issued = IssuedKey(
        full_key=format_key(prefix, secret, is_production),
        key_id=key.id,
        key_prefix=prefix,
    )
    return key, issued


async def verify_key(
    raw: str, pepper: str, session: AsyncSession
) -> ApiKey | None:
    """Return the key row when valid and usable, else None.

    Cost is the same whether the prefix is unknown or the secret is wrong: one
    indexed read, then one HMAC compare. That keeps prefix enumeration useless.
    """
    try:
        prefix, secret = split_key(raw)
    except KeyFormatError:
        return None

    result = await session.execute(select(ApiKey).where(ApiKey.key_prefix == prefix))
    key = result.scalar_one_or_none()
    if key is None:
        return None
    if not hmac.compare_digest(key.secret_hash, hash_secret(secret, pepper)):
        return None
    if not is_usable(key):
        return None
    return key


def is_usable(key: ApiKey) -> bool:
    """Active, not revoked, not expired. Used by verify_key and by tests."""
    if not key.is_active or key.revoked_at is not None:
        return False
    return key.expires_at is None or key.expires_at > datetime.now(UTC)


def has_scope(key: ApiKey, required: str) -> bool:
    """`*` means all scopes. Absent scope means the key cannot do this."""
    return "*" in key.scopes or required in key.scopes


async def touch_key(key: ApiKey, session: AsyncSession, now: datetime | None = None) -> None:
    """Record last use, at most once an hour.

    Written on every call it would mean one UPDATE per widget request. Coarse
    is fine: the question admins ask is "is this key still in use?", and hourly
    answers that while keeping the hot path free of unconditional writes.
    """
    now = now or datetime.now(UTC)
    last = key.last_used_at
    if last is not None and (now - last).total_seconds() < 3600:
        return
    key.last_used_at = now
    await session.flush()


async def revoke_key(key: ApiKey, session: AsyncSession) -> None:
    key.is_active = False
    key.revoked_at = datetime.now(UTC)
    await session.flush()
