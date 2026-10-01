"""Row Level Security behaviour.

These are the tests that matter most in the whole suite. If RLS is wrong, every
other guarantee in the codebase is decorative, and the failure is silent: the
application keeps working and quietly serves another tenant's rows.

Every test runs against a real Postgres because RLS is enforced by the database,
not by Python. `--run-db` is required.

Each test opens its own transaction with `SET LOCAL`, matching production: the
scope applies to one transaction and unwinds on commit or rollback, so a
connection returning to the pool cannot carry a tenant into the next request.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import ProgrammingError

from app.db.rls import set_bypass_rls, set_tenant, set_user
from app.models.tenant import Tenant

pytestmark = pytest.mark.integration


async def _count(db_session, model) -> int:
    result = await db_session.execute(select(func.count()).select_from(model))
    return result.scalar_one()


@pytest.mark.asyncio
async def test_unset_scope_returns_nothing(db_session, make_tenant) -> None:
    """Fail closed: no GUC set means zero rows, never every row.

    This is the property that makes a forgotten `SET LOCAL` fail loudly rather
    than leaking a whole tenant's data.
    """
    await make_tenant(slug="acme")

    # Bypass only to seed, then drop it so we are back to an unscoped session.
    await set_bypass_rls(db_session)
    await db_session.commit()
    await db_session.rollback()

    assert await _count(db_session, Tenant) == 0


@pytest.mark.asyncio
async def test_tenant_sees_only_its_own_row(db_session, make_tenant) -> None:
    """Two tenants, one scope, one row."""
    first = await make_tenant(slug="acme")
    # The second tenant is what makes the assertion meaningful: if the policy were
    # missing entirely, this test would still see exactly one row.
    await make_tenant(slug="globex")
    await db_session.commit()

    await set_bypass_rls(db_session)
    await db_session.commit()
    await db_session.rollback()

    await set_tenant(db_session, str(first.id))
    rows = (await db_session.execute(select(Tenant))).scalars().all()
    assert [row.slug for row in rows] == ["acme"]


@pytest.mark.asyncio
async def test_bypass_sees_every_tenant(db_session, make_tenant) -> None:
    """The internal-admin path, used for key lookup and migrations."""
    await make_tenant(slug="acme")
    await make_tenant(slug="globex")
    await db_session.commit()

    await set_bypass_rls(db_session)
    await db_session.commit()
    await db_session.rollback()

    await set_bypass_rls(db_session)
    assert await _count(db_session, Tenant) == 2


@pytest.mark.asyncio
async def test_insert_outside_the_tenant_is_refused(db_session, make_tenant) -> None:
    """WITH CHECK, not just USING.

    A row that passes a SELECT policy can still be written against the wrong
    tenant unless the INSERT policy checks `tenant_id` too.
    """
    first = await make_tenant(slug="acme")
    await make_tenant(slug="globex")
    await db_session.commit()

    await set_bypass_rls(db_session)
    await db_session.commit()
    await db_session.rollback()

    await set_tenant(db_session, str(first.id))
    db_session.add(
        Tenant(slug="smuggled", name="Smuggled", vertical_pack_slug="sales")
    )
    # The specific exception matters: RLS rejecting a row is the guarantee working,
    # and catching bare `Exception` would also pass if this failed for some unrelated
    # reason such as a null constraint or a dropped table.
    with pytest.raises(ProgrammingError, match="row-level security"):
        await db_session.commit()
    await db_session.rollback()


@pytest.mark.asyncio
async def test_catalog_items_are_invisible_across_tenants(db_session, make_tenant) -> None:
    """Not just the tenant table: the content tables enforce it too."""
    from app.models.catalog import CatalogItem

    first = await make_tenant(slug="acme")
    second = await make_tenant(slug="globex")

    db_session.add(
        CatalogItem(
            tenant_id=first.id, entity_type="product", slug="widget",
            name="Widget", status="active", search_text="widget",
        )
    )
    db_session.add(
        CatalogItem(
            tenant_id=second.id, entity_type="product", slug="gadget",
            name="Gadget", status="active", search_text="gadget",
        )
    )
    await db_session.commit()

    await set_bypass_rls(db_session)
    await db_session.commit()
    await db_session.rollback()

    await set_tenant(db_session, str(first.id))
    rows = (await db_session.execute(select(CatalogItem.name))).scalars().all()
    assert rows == ["Widget"]


@pytest.mark.asyncio
async def test_user_table_is_not_readable_by_a_tenant_scope(db_session, make_tenant) -> None:
    """Password hashes must not be reachable through a tenant scope.

    `user` carries no tenant_id, so a uniform policy cannot apply. It is guarded
    by `app.bypass_rls()` alone, which is why the policy has to exist *and* RLS
    has to be enabled on the table.
    """
    from app.integrations.passwords import hash_password
    from app.models.identity import User

    await make_tenant(slug="acme")
    db_session.add(
        User(
            email="owner@acme.example",
            password_hash=hash_password("a-long-enough-password"),
            display_name="Owner",
        )
    )
    await db_session.commit()

    await set_bypass_rls(db_session)
    await db_session.commit()
    await db_session.rollback()

    # A tenant scope is not enough: no bypass, no users.
    await set_tenant(db_session, str(uuid.uuid4()))
    assert await _count(db_session, User) == 0

    # Internal admin path sees them.
    await db_session.rollback()
    await set_bypass_rls(db_session)
    assert await _count(db_session, User) == 1


@pytest.mark.asyncio
async def test_membership_reads_are_limited_to_the_user_or_tenant(db_session, make_tenant) -> None:
    """A user can list their own tenants; they cannot list another tenant's staff."""
    from app.integrations.passwords import hash_password
    from app.models.identity import Membership, User

    first = await make_tenant(slug="acme")
    second = await make_tenant(slug="globex")

    me = User(
        email="me@acme.example",
        password_hash=hash_password("a-long-enough-password"),
        display_name="Me",
    )
    other = User(
        email="other@globex.example",
        password_hash=hash_password("a-long-enough-password"),
        display_name="Other",
    )
    db_session.add_all([me, other])
    await db_session.flush()
    db_session.add_all(
        [
            Membership(user_id=me.id, tenant_id=first.id, role="owner"),
            Membership(user_id=other.id, tenant_id=second.id, role="owner"),
        ]
    )
    await db_session.commit()

    await set_bypass_rls(db_session)
    await db_session.commit()
    await db_session.rollback()

    # Acting as `me` on tenant `acme`: sees their own row only.
    await set_tenant(db_session, str(first.id))
    await set_user(db_session, str(me.id))
    rows = (await db_session.execute(select(Membership.user_id))).scalars().all()
    assert rows == [me.id]


@pytest.mark.asyncio
async def test_refresh_token_readable_by_its_own_user(db_session, make_tenant) -> None:
    """Internal admins have tenant_id NULL, so refresh needs a bespoke policy."""
    from app.integrations.passwords import hash_password
    from app.models.identity import User
    from app.models.tenant import RefreshToken

    await make_tenant(slug="acme")
    admin = User(
        email="staff@smart-agent.invalid",
        password_hash=hash_password("a-long-enough-password"),
        display_name="Staff",
        is_internal_admin=True,
    )
    db_session.add(admin)
    await db_session.flush()
    db_session.add(
        RefreshToken(
            user_id=admin.id, tenant_id=None, token_hash="a" * 64,
            family_id=uuid.uuid4(), expires_at=datetime.now(UTC) + timedelta(days=1),
        )
    )
    await db_session.commit()

    await set_bypass_rls(db_session)
    await db_session.commit()
    await db_session.rollback()

    # No tenant in scope, so only the user match can let this through.
    await set_user(db_session, str(admin.id))
    assert await _count(db_session, RefreshToken) == 1


@pytest.mark.asyncio
async def test_scope_does_not_survive_the_transaction(db_session, make_tenant) -> None:
    """SET LOCAL unwinds on commit.

    This is the leak that matters most: without it, a pooled connection would
    hand the next request someone else's tenant scope.
    """
    tenant = await make_tenant(slug="acme")
    await db_session.commit()

    await set_bypass_rls(db_session)
    await db_session.commit()
    await db_session.rollback()

    await set_tenant(db_session, str(tenant.id))
    assert await _count(db_session, Tenant) == 1

    await db_session.commit()

    # Same session, new transaction, no GUC set.
    assert await _count(db_session, Tenant) == 0
