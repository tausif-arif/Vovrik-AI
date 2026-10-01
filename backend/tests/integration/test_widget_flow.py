"""End-to-end widget and auth flow over real HTTP against a real database.

The unit tests can all pass while the request wiring is wrong, because a dependency
that supplies the wrong session still type-checks. These tests exist for the wiring:
they go through the real app, the real dependency chain and the real RLS policies, so
a request that would read the wrong tenant's rows fails here.

`--run-db` is required.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.rls import set_bypass_rls
from app.integrations.passwords import hash_password
from app.main import create_app
from app.models.identity import Membership, User
from app.models.tenant import RefreshToken
from app.services.api_keys import build_api_key

pytestmark = pytest.mark.integration

ORIGIN = "https://shop.example.com"
GLOBEX_ORIGIN = "https://globex.example.com"
PASSWORD = "a-long-enough-password"
OWNER_EMAIL = "owner@acme.example"


@pytest.fixture
async def live_client(db_settings: Settings) -> AsyncIterator[httpx.AsyncClient]:
    """The real app, lifespan included, pointed at the test schema.

    An async client over ASGI transport rather than `TestClient`, because
    `TestClient` runs the app on a private event loop while the fixtures share the
    test's loop. The connection pool then ends up holding futures from a loop that
    has already closed, which surfaces as "Future attached to a different loop"
    during teardown rather than as a real failure.

    The lifespan is entered by hand rather than through a transport feature, so the
    dependency list is unchanged: `lifespan` is already an async context manager, so
    nothing is being reimplemented here.
    """
    app = create_app(db_settings)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client


async def _seed_owner(db_session: AsyncSession, tenant) -> User:
    """A user with an owner membership.

    The membership is required, not incidental: login treats a user without one as a
    failed attempt so that membership cannot be probed, so a test that omits it is
    testing "no such member" rather than "wrong password".
    """
    user = User(
        email=OWNER_EMAIL,
        password_hash=hash_password(PASSWORD),
        display_name=OWNER_EMAIL.split("@", 1)[0],
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(Membership(user_id=user.id, tenant_id=tenant.id, role="owner"))
    await db_session.commit()
    await set_bypass_rls(db_session)
    return user


async def _issue_widget_key(
    db_session: AsyncSession, db_settings: Settings, tenant_id: uuid.UUID, label: str
) -> str:
    """Mint a widget key hashed with the pepper the running app is configured with.

    Using a test-only pepper would make verification in the request path behave
    differently from production, which is exactly the kind of difference these tests
    exist to rule out.
    """
    row, issued = build_api_key(
        tenant_id=tenant_id,
        key_type="widget_public",
        scopes=["widget"],
        label=label,
        pepper=db_settings.api_key_hash_pepper,
        is_production=False,
    )
    db_session.add(row)
    await db_session.commit()
    await set_bypass_rls(db_session)
    return issued.full_key


async def _login(live_client: httpx.AsyncClient, tenant_id: uuid.UUID) -> dict:
    response = await live_client.post(
        "/v1/auth/login",
        json={
            "email": OWNER_EMAIL,
            "password": PASSWORD,
            "tenant_id": str(tenant_id),
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


# ---------------------------------------------------------------------------
# widget
# ---------------------------------------------------------------------------


@pytest.fixture
async def widget_key(
    db_session: AsyncSession, db_settings: Settings, make_tenant
) -> tuple[uuid.UUID, str]:
    """A tenant with one registered origin and a widget key."""
    tenant = await make_tenant(slug="acme", origins=[ORIGIN])
    full_key = await _issue_widget_key(db_session, db_settings, tenant.id, "e2e")
    return tenant.id, full_key


async def test_widget_session_exchange(live_client: httpx.AsyncClient, widget_key) -> None:
    tenant_id, full_key = widget_key
    response = await live_client.post(
        "/v1/widget/session",
        headers={"X-Widget-Public-Key": full_key, "Origin": ORIGIN},
        json={"visitor": {"locale": "en", "timezone": "UTC"}},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["session_token"]
    assert body["expires_in"] > 0
    # The tenant payload is deliberately thin. Quotas, limits and ids are not
    # published to a browser: they tell a visitor how close they are to a ceiling.
    assert set(body["tenant"]) == {"name", "locale", "timezone"}
    assert body["tenant"]["name"] == "Acme"


async def test_widget_session_rejects_an_unregistered_origin(
    live_client: httpx.AsyncClient, widget_key
) -> None:
    _tenant_id, full_key = widget_key
    response = await live_client.post(
        "/v1/widget/session",
        headers={"X-Widget-Public-Key": full_key, "Origin": "https://evil.example.com"},
        json={"visitor": {"locale": "en", "timezone": "UTC"}},
    )
    assert response.status_code == 403


async def test_widget_session_rejects_a_bad_key(
    live_client: httpx.AsyncClient, widget_key
) -> None:
    _tenant_id, _full_key = widget_key
    unknown_prefix = await live_client.post(
        "/v1/widget/session",
        headers={"X-Widget-Public-Key": "sk_test_aaaaaaaaaa_" + "s" * 32, "Origin": ORIGIN},
        json={"visitor": {"locale": "en", "timezone": "UTC"}},
    )
    # Wrong secret on a real prefix must look identical, otherwise the response
    # tells an attacker which half of the key they guessed correctly.
    wrong_secret = await live_client.post(
        "/v1/widget/session",
        headers={
            "X-Widget-Public-Key": _tenant_key_with_bad_secret(widget_key),
            "Origin": ORIGIN,
        },
        json={"visitor": {"locale": "en", "timezone": "UTC"}},
    )
    assert unknown_prefix.status_code == 401
    assert wrong_secret.status_code == 401
    assert _comparable_body(unknown_prefix) == _comparable_body(wrong_secret)


def _comparable_body(response: httpx.Response) -> dict:
    """The response body minus the per-request trace id.

    Two failure responses must be indistinguishable, but `trace_id` is generated per
    request so that an operator can correlate one call. Dropping it is what lets this
    test compare the parts an attacker can actually learn from.
    """
    body = response.json()
    body.pop("trace_id", None)
    return body


def _tenant_key_with_bad_secret(widget_key) -> str:
    """The real key with one character of the secret flipped."""
    _tenant_id, full_key = widget_key
    prefix, secret = full_key.rsplit("_", 1)
    flipped = ("x" if secret[-1] != "x" else "y")
    return f"{prefix}_{secret[:-1]}{flipped}"


async def test_widget_config_requires_a_matching_session(
    live_client: httpx.AsyncClient, widget_key
) -> None:
    _tenant_id, full_key = widget_key
    created = await live_client.post(
        "/v1/widget/session",
        headers={"X-Widget-Public-Key": full_key, "Origin": ORIGIN},
        json={"visitor": {"locale": "en", "timezone": "UTC"}},
    )
    token = created.json()["session_token"]

    ok = await live_client.get(
        "/v1/widget/config",
        headers={
            "X-Widget-Public-Key": full_key,
            "Origin": ORIGIN,
            "Authorization": f"Bearer {token}",
        },
    )
    assert ok.status_code == 200, ok.text

    missing = await live_client.get(
        "/v1/widget/config",
        headers={"X-Widget-Public-Key": full_key, "Origin": ORIGIN},
    )
    assert missing.status_code == 401


async def test_a_session_token_cannot_be_replayed_against_another_tenant(
    db_session: AsyncSession,
    live_client: httpx.AsyncClient,
    widget_key,
    make_tenant,
    db_settings: Settings,
) -> None:
    """Two valid credentials, wrong pairing, must fail.

    The session token is signed and unexpired and the widget key is valid; the only
    thing wrong is that they belong to different tenants. If this passes, one
    customer's chat session works against another customer's tenant.
    """
    _tenant_a_id, key_a = widget_key
    tenant_b = await make_tenant(slug="globex", origins=[GLOBEX_ORIGIN])
    key_b = await _issue_widget_key(db_session, db_settings, tenant_b.id, "e2e-b")

    created = await live_client.post(
        "/v1/widget/session",
        headers={"X-Widget-Public-Key": key_a, "Origin": ORIGIN},
        json={"visitor": {"locale": "en", "timezone": "UTC"}},
    )
    session_a = created.json()["session_token"]

    crossed = await live_client.get(
        "/v1/widget/config",
        headers={
            "X-Widget-Public-Key": key_b,
            "Origin": GLOBEX_ORIGIN,
            "Authorization": f"Bearer {session_a}",
        },
    )
    assert crossed.status_code == 401, crossed.text


# ---------------------------------------------------------------------------
# admin auth
# ---------------------------------------------------------------------------


@pytest.fixture
async def owner(
    db_session: AsyncSession, make_tenant
) -> tuple[uuid.UUID, User]:
    tenant = await make_tenant(slug="acme")
    user = await _seed_owner(db_session, tenant)
    return tenant.id, user


async def test_login_reads_the_user_row_which_needs_bypass(
    live_client: httpx.AsyncClient, owner
) -> None:
    """Login must work.

    `user` has no tenant_id, so its policy is `app.bypass_rls()` alone. If login ran
    on the tenant-scoped session it would find no user and report invalid credentials
    for every password ever typed.
    """
    tenant_id, _user = owner
    body = await _login(live_client, tenant_id)
    assert body["user"]["email"] == OWNER_EMAIL
    assert body["user"]["tenant_id"] == str(tenant_id)
    assert body["access_token"]
    assert body["refresh_token"]


async def test_login_with_a_wrong_password_is_rejected(
    live_client: httpx.AsyncClient, owner
) -> None:
    tenant_id, _user = owner
    response = await live_client.post(
        "/v1/auth/login",
        json={"email": OWNER_EMAIL, "password": "not-the-password", "tenant_id": str(tenant_id)},
    )
    assert response.status_code == 401


async def test_login_as_an_unknown_email_is_indistinguishable(
    live_client: httpx.AsyncClient, owner
) -> None:
    """No such user and wrong password must return the same body.

    Otherwise the endpoint is an email-enumeration oracle, and the dummy-hash check
    in the service would be pointless.
    """
    tenant_id, _user = owner
    unknown = await live_client.post(
        "/v1/auth/login",
        json={"email": "nobody@example.com", "password": PASSWORD, "tenant_id": str(tenant_id)},
    )
    wrong = await live_client.post(
        "/v1/auth/login",
        json={"email": OWNER_EMAIL, "password": "not-the-password", "tenant_id": str(tenant_id)},
    )
    assert unknown.status_code == wrong.status_code == 401
    assert _comparable_body(unknown) == _comparable_body(wrong)


async def test_me_reads_only_the_token(live_client: httpx.AsyncClient, owner) -> None:
    tenant_id, _user = owner
    login = await _login(live_client, tenant_id)

    me = await live_client.get(
        "/v1/auth/me", headers={"Authorization": f"Bearer {login['access_token']}"}
    )
    assert me.status_code == 200, me.text
    assert me.json()["email"] == OWNER_EMAIL
    assert me.json()["tenant_id"] == str(tenant_id)


async def test_me_rejects_a_missing_token(live_client: httpx.AsyncClient, owner) -> None:
    tenant_id, _user = owner
    await _login(live_client, tenant_id)
    assert (await live_client.get("/v1/auth/me")).status_code == 401


async def test_refresh_rotates_and_the_old_token_stops_working(
    live_client: httpx.AsyncClient, owner
) -> None:
    """Rotation with reuse detection.

    Presenting a spent refresh token fails. That is what makes a stolen refresh token
    detectable rather than indefinitely replayable.
    """
    tenant_id, _user = owner
    login = await _login(live_client, tenant_id)

    first = await live_client.post(
        "/v1/auth/refresh", json={"refresh_token": login["refresh_token"]}
    )
    assert first.status_code == 200, first.text
    rotated = first.json()["refresh_token"]
    assert rotated != login["refresh_token"]

    replay = await live_client.post(
        "/v1/auth/refresh", json={"refresh_token": login["refresh_token"]}
    )
    assert replay.status_code == 401


async def test_a_refresh_token_is_not_usable_as_an_access_token(
    live_client: httpx.AsyncClient, owner
) -> None:
    """A stolen refresh token must not read the admin API.

    Refresh tokens are opaque random strings rather than JWTs, so they cannot validate
    as a token at all. This pins that: if someone "improves" them into JWTs without a
    `typ` check, this test fails.
    """
    tenant_id, _user = owner
    login = await _login(live_client, tenant_id)

    response = await live_client.get(
        "/v1/auth/me", headers={"Authorization": f"Bearer {login['refresh_token']}"}
    )
    assert response.status_code == 401


async def test_refresh_token_rows_are_written_and_revoked(
    db_session: AsyncSession, live_client: httpx.AsyncClient, owner
) -> None:
    tenant_id, user = owner
    login = await _login(live_client, tenant_id)

    rows = (
        (await db_session.execute(select(RefreshToken).where(RefreshToken.user_id == user.id)))
        .scalars()
        .all()
    )
    assert len(rows) == 1
    assert rows[0].expires_at > datetime.now(UTC)

    logout = await live_client.post(
        "/v1/auth/logout", json={"refresh_token": login["refresh_token"]}
    )
    assert logout.status_code == 204

    after = await live_client.post(
        "/v1/auth/refresh", json={"refresh_token": login["refresh_token"]}
    )
    assert after.status_code == 401


async def test_change_password_revokes_existing_sessions(
    db_session: AsyncSession, live_client: httpx.AsyncClient, owner
) -> None:
    tenant_id, _user = owner
    login = await _login(live_client, tenant_id)

    changed = await live_client.post(
        "/v1/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "a-much-longer-password"},
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )
    assert changed.status_code == 204, changed.text

    # Every existing session is invalidated, so a password change actually ends the
    # attacker's access rather than only changing the password.
    after = await live_client.post(
        "/v1/auth/refresh", json={"refresh_token": login["refresh_token"]}
    )
    assert after.status_code == 401


async def test_change_password_refuses_a_wrong_current_password(
    live_client: httpx.AsyncClient, owner
) -> None:
    tenant_id, _user = owner
    login = await _login(live_client, tenant_id)

    response = await live_client.post(
        "/v1/auth/change-password",
        json={"current_password": "not-the-password", "new_password": "a-much-longer-password"},
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )
    assert response.status_code == 401
