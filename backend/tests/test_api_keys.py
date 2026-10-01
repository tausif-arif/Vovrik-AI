"""API key format, hashing and verification.

These are the tests that matter most for security, so they cover the failure
modes an attacker would actually try: malformed input, unknown prefix, wrong
secret, revoked key, expired key.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.db.rls import set_bypass_rls
from app.models.tenant import ApiKey
from app.services.api_keys import (
    KeyFormatError,
    build_api_key,
    format_key,
    hash_secret,
    is_usable,
    split_key,
    verify_key,
)


def test_key_roundtrips_through_format_and_split() -> None:
    raw = format_key("abcdefghij", "s" * 32, is_production=True)
    assert raw == "sk_live_abcdefghij_" + "s" * 32
    assert split_key(raw) == ("abcdefghij", "s" * 32)


def test_test_marker_is_used_outside_production() -> None:
    assert format_key("abcdefghij", "s" * 32, is_production=False).startswith("sk_test_")


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "not-a-key",
        "sk_live_tooshort_secret",
        "sk_prod_abcdefghij_secret",          # unknown env marker
        "pk_live_abcdefghij_secret",          # wrong prefix
        "sk_live_abcdefghij_short",           # secret too short
        "sk_live_abcdefghij_" + "s" * 33,     # secret too long
        "sk_live_abcdefghij_s" * 4,           # extra segments
    ],
)
def test_malformed_keys_raise(raw: str) -> None:
    with pytest.raises(KeyFormatError):
        split_key(raw)


def test_hash_secret_is_stable_and_pepper_dependent() -> None:
    """Same secret with different peppers must not collide."""
    assert hash_secret("secret", "pepper-a") == hash_secret("secret", "pepper-a")
    assert hash_secret("secret", "pepper-a") != hash_secret("secret", "pepper-b")
    # Fits the column.
    assert len(hash_secret("secret", "pepper-a")) == 64


@pytest.mark.asyncio
@pytest.mark.integration
async def test_verify_accepts_a_freshly_issued_key(db_session, make_tenant) -> None:
    """Full round trip: build a row, format the key, verify it."""
    tenant = await make_tenant()

    await set_bypass_rls(db_session)
    row, issued = build_api_key(
        tenant_id=tenant.id,
        key_type="widget_public",
        scopes=["widget"],
        label="test",
        pepper="pepper",
        is_production=False,
    )
    db_session.add(row)
    await db_session.commit()

    await set_bypass_rls(db_session)
    found = await verify_key(issued.full_key, "pepper", db_session)
    assert found is not None
    assert found.key_prefix == issued.key_prefix


@pytest.mark.asyncio
@pytest.mark.integration
async def test_verify_rejects_wrong_secret(db_session, make_tenant) -> None:
    """The secret half of the key is what carries the security."""
    tenant = await make_tenant()

    await set_bypass_rls(db_session)
    row, issued = build_api_key(
        tenant_id=tenant.id,
        key_type="widget_public",
        scopes=["widget"],
        label=None,
        pepper="pepper",
        is_production=False,
    )
    db_session.add(row)
    await db_session.commit()

    # Verification runs on the internal-admin path: `api_key` is readable only
    # under bypass, so a tenant can never enumerate another tenant's keys. Set
    # after the commit, because SET LOCAL unwinds at commit.
    await set_bypass_rls(db_session)
    # Flip one character of the secret half. The prefix still matches a real row,
    # so rejection can only come from the HMAC comparison.
    tampered = issued.full_key[:-1] + ("x" if issued.full_key[-1] != "x" else "y")
    assert await verify_key(tampered, "pepper", db_session) is None


@pytest.mark.asyncio
@pytest.mark.integration
async def test_verify_rejects_wrong_pepper(db_session, make_tenant) -> None:
    """Rotating the pepper invalidates every issued key. Worth knowing."""
    tenant = await make_tenant()

    await set_bypass_rls(db_session)
    row, issued = build_api_key(
        tenant_id=tenant.id,
        key_type="widget_public",
        scopes=["widget"],
        label=None,
        pepper="old-pepper",
        is_production=False,
    )
    db_session.add(row)
    await db_session.commit()

    # Verification runs on the internal-admin path: `api_key` is readable only
    # under bypass, so a tenant can never enumerate another tenant's keys. Set
    # after the commit, because SET LOCAL unwinds at commit.
    await set_bypass_rls(db_session)
    assert await verify_key(issued.full_key, "new-pepper", db_session) is None


@pytest.mark.asyncio
@pytest.mark.integration
async def test_verify_rejects_unknown_prefix_without_error(db_session) -> None:
    assert await verify_key(format_key("zzzzzzzzzz", "s" * 32, True), "pepper", db_session) is None


@pytest.mark.asyncio
@pytest.mark.integration
async def test_verify_rejects_malformed_key(db_session) -> None:
    assert await verify_key("garbage", "pepper", db_session) is None


@pytest.mark.asyncio
@pytest.mark.integration
async def test_verify_rejects_revoked_and_expired_keys(db_session, make_tenant) -> None:
    tenant = await make_tenant()

    revoked_row, revoked = build_api_key(
        tenant.id, "widget_public", ["widget"], None, "pepper", False
    )
    revoked_row.revoked_at = datetime.now(UTC)
    expired_row, expired = build_api_key(
        tenant.id, "widget_public", ["widget"], None, "pepper", False
    )
    expired_row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    inactive_row, inactive = build_api_key(
        tenant.id, "widget_public", ["widget"], None, "pepper", False
    )
    inactive_row.is_active = False

    db_session.add_all([revoked_row, expired_row, inactive_row])
    await db_session.commit()

    # Same internal-admin lookup path as the other verify tests.
    await set_bypass_rls(db_session)
    assert await verify_key(revoked.full_key, "pepper", db_session) is None
    assert await verify_key(expired.full_key, "pepper", db_session) is None
    assert await verify_key(inactive.full_key, "pepper", db_session) is None


def test_is_usable_accepts_a_plain_active_key() -> None:
    key = ApiKey(
        tenant_id=uuid.uuid4(),
        key_type="server",
        key_prefix="abcdefghij",
        secret_hash="a" * 64,
        scopes=["*"],
        is_active=True,
    )
    assert is_usable(key)
