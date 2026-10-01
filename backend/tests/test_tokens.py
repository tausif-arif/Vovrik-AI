"""Access and widget token handling."""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime

import jwt
import pytest

from app.errors import SessionExpired
from app.services.tokens import (
    ALGORITHM,
    ISSUER,
    TokenError,
    access_claims_from_payload,
    create_access_token,
    decode_token,
)
from app.services.widget_sessions import (
    create_widget_token,
    decode_widget_token,
    hash_visitor,
    new_session_id,
)


def test_access_token_roundtrip(settings) -> None:
    user_id, tenant_id = uuid.uuid4(), uuid.uuid4()
    token, expires_at = create_access_token(
        settings,
        user_id=user_id,
        email="owner@acme.example",
        tenant_id=tenant_id,
        role="owner",
        is_internal_admin=False,
    )

    payload = decode_token(settings, token, "access")
    claims = access_claims_from_payload(payload)

    assert claims.user_id == user_id
    assert claims.tenant_id == tenant_id
    assert claims.role == "owner"
    assert claims.email == "owner@acme.example"
    assert expires_at > datetime.now(UTC)


def test_internal_admin_has_no_tenant(settings) -> None:
    token, _ = create_access_token(
        settings,
        user_id=uuid.uuid4(),
        email="staff@smart-agent.invalid",
        tenant_id=None,
        role=None,
        is_internal_admin=True,
    )
    claims = access_claims_from_payload(decode_token(settings, token, "access"))
    assert claims.tenant_id is None
    assert claims.is_internal_admin is True


def test_wrong_type_is_rejected(settings) -> None:
    """A refresh token must never work as an access token."""
    token, _ = create_access_token(
        settings, uuid.uuid4(), "a@b.example", None, None, False
    )
    with pytest.raises(TokenError):
        decode_token(settings, token, "refresh")


def test_token_signed_with_another_secret_is_rejected(settings) -> None:
    other = settings.model_copy(update={"jwt_secret": "y" * 48})
    token, _ = create_access_token(
        settings, uuid.uuid4(), "a@b.example", None, None, False
    )
    with pytest.raises(TokenError):
        decode_token(other, token, "access")


def test_alg_none_is_rejected(settings) -> None:
    """The classic algorithm-confusion attack.

    A token claiming `alg: none` must be refused, which is why decode always
    pins `algorithms=[HS256]` instead of trusting the header.
    """
    forged = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "typ": "access",
            "iss": ISSUER,
            "iat": int(time.time()),
            "exp": int(time.time()) + 60,
        },
        key="",
        algorithm="none",
    )
    with pytest.raises(TokenError):
        decode_token(settings, forged, "access")


def test_expired_token_is_rejected(settings) -> None:
    expired = settings.model_copy(update={"access_token_ttl_minutes": -10})
    token, _ = create_access_token(expired, uuid.uuid4(), "a@b.example", None, None, False)
    with pytest.raises(TokenError):
        decode_token(settings, token, "access")


def test_garbage_is_rejected(settings) -> None:
    with pytest.raises(TokenError):
        decode_token(settings, "not.a.token", "access")


def test_widget_token_roundtrip(settings) -> None:
    tenant_id, session_id = uuid.uuid4(), new_session_id()
    token, expires_at = create_widget_token(settings, tenant_id, session_id, "visitor-abc")

    session = decode_widget_token(settings, token)
    assert session.tenant_id == tenant_id
    assert session.session_id == session_id
    assert session.visitor_id == "visitor-abc"
    assert expires_at > datetime.now(UTC)


def test_admin_access_token_is_not_a_widget_token(settings) -> None:
    """Cross-surface replay: an admin token must not open a widget session."""
    admin_token, _ = create_access_token(
        settings, uuid.uuid4(), "a@b.example", uuid.uuid4(), "owner", False
    )
    with pytest.raises(SessionExpired):
        decode_widget_token(settings, admin_token)


def test_widget_token_requires_the_right_issuer(settings) -> None:
    forged = jwt.encode(
        {
            "tid": str(uuid.uuid4()),
            "sid": str(uuid.uuid4()),
            "typ": "widget_session",
            "iss": "somewhere-else",
            "iat": int(time.time()),
            "exp": int(time.time()) + 60,
        },
        settings.jwt_secret,
        algorithm=ALGORITHM,
    )
    with pytest.raises(SessionExpired):
        decode_widget_token(settings, forged)


def test_visitor_hash_is_stable_and_salted() -> None:
    """Same visitor, same hash; different salt, different hash.

    Salted so a visitor cannot be recognised across tenants by hashing their own
    IP and comparing.
    """
    first = hash_visitor("1.2.3.4", "Mozilla/5.0", "salt-a")
    assert first == hash_visitor("1.2.3.4", "Mozilla/5.0", "salt-a")
    assert first != hash_visitor("1.2.3.4", "Mozilla/5.0", "salt-b")
    assert first != hash_visitor("1.2.3.5", "Mozilla/5.0", "salt-a")
    assert len(first) == 32


def test_visitor_hash_handles_missing_values() -> None:
    """No IP and no user agent must not raise; browsers and scripts differ."""
    assert hash_visitor(None, None, "salt")


def test_new_session_ids_are_unique() -> None:
    assert len({new_session_id() for _ in range(100)}) == 100
