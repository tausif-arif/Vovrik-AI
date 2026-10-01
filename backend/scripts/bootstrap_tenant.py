"""Create the first tenant, so the platform has somewhere to log in.

There is no signup flow in P0, so provisioning is a script. It is idempotent per
slug, which matters because the first thing anyone does after a failed run is run
it again: re-running for an existing tenant updates it and skips key creation
rather than orphaning half a tenant.

Run it against the owner connection. `tenant`, `vertical_pack` and `api_key` are
platform-admin tables with policies that require `app.bypass_rls()`, so a runtime
request cannot create a tenant, which is the point.

Usage
-----
    uv run python -m scripts.bootstrap_tenant \
        --slug acme --name "Acme Motors" --pack sales \
        --origin https://www.acme.example \
        --admin-email you@acme.example \
        --admin-password "a long password"
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy import select

from app.config import get_settings
from app.db.rls import set_bypass_rls
from app.db.session import create_engine, create_session_factory
from app.integrations.passwords import hash_password
from app.models.config_tables import VerticalPack
from app.models.identity import Membership, User
from app.models.tenant import ApiKey, Tenant, TenantDomain
from app.services.api_keys import build_api_key

DEFAULT_PACK = {
    "name": "Sales",
    "greeting": "Hi! How can I help you today?",
    "chips": [],
}


async def ensure_pack(session, slug: str, name: str | None) -> VerticalPack:
    pack = (
        await session.execute(select(VerticalPack).where(VerticalPack.slug == slug))
    ).scalar_one_or_none()
    if pack is None:
        pack = VerticalPack(slug=slug, name=name or slug.title(), definition=dict(DEFAULT_PACK))
        session.add(pack)
        await session.flush()
    return pack


async def ensure_tenant(session, slug: str, name: str, pack_slug: str) -> Tenant:
    tenant = (
        await session.execute(select(Tenant).where(Tenant.slug == slug))
    ).scalar_one_or_none()
    if tenant is None:
        tenant = Tenant(slug=slug, name=name, vertical_pack_slug=pack_slug, status="active")
        session.add(tenant)
        await session.flush()
    else:
        tenant.name = name
        tenant.vertical_pack_slug = pack_slug
        await session.flush()
    return tenant


async def ensure_domains(session, tenant: Tenant, origins: list[str]) -> None:
    """Register origins, skipping ones already present.

    Adds only. Removing a domain is a deliberate act through the dashboard, not a
    side effect of re-running a provisioning script: an operator re-running this
    after an incident should not silently reopen or close a customer's origins.
    """
    existing = set(
        (
            await session.execute(
                select(TenantDomain.origin).where(TenantDomain.tenant_id == tenant.id)
            )
        )
        .scalars()
        .all()
    )
    added = []
    for origin in origins:
        if origin in existing:
            continue
        session.add(TenantDomain(tenant_id=tenant.id, origin=origin, is_widget_origin=True))
        added.append(origin)
    await session.flush()
    return added


async def ensure_admin(
    session, tenant: Tenant, email: str, password: str
) -> tuple[User, bool]:
    email = email.strip().lower()
    user = (
        await session.execute(select(User).where(User.email == email))
    ).scalar_one_or_none()
    created = False
    if user is None:
        user = User(
            email=email,
            password_hash=hash_password(password),
            display_name=email.split("@", 1)[0],
        )
        session.add(user)
        await session.flush()
        created = True

    membership = (
        await session.execute(
            select(Membership).where(
                Membership.user_id == user.id, Membership.tenant_id == tenant.id
            )
        )
    ).scalar_one_or_none()
    if membership is None:
        session.add(Membership(user_id=user.id, tenant_id=tenant.id, role="owner"))
        await session.flush()
    return user, created


async def existing_key_count(session, tenant: Tenant) -> int:
    rows = await session.execute(
        select(ApiKey.id).where(ApiKey.tenant_id == tenant.id, ApiKey.is_active.is_(True))
    )
    return len(rows.scalars().all())


async def issue_keys(
    session, tenant: Tenant, pepper: str, is_production: bool
) -> list[tuple[str, str]]:
    """Mint a server key and a widget public key. Printed once, never stored."""
    issued_keys = []
    for key_type, scopes, label in (
        ("server", ["*"], "bootstrap server key"),
        ("widget_public", ["widget"], "bootstrap widget key"),
    ):
        row, issued = build_api_key(
            tenant_id=tenant.id,
            key_type=key_type,
            scopes=scopes,
            label=label,
            pepper=pepper,
            is_production=is_production,
        )
        session.add(row)
        issued_keys.append((key_type, issued.full_key))
    return issued_keys


async def run(args: argparse.Namespace) -> int:
    settings = get_settings()
    # The shared engine factory, not a bare create_async_engine: it is what puts
    # DB_SCHEMA in the connection's search_path. Without it every table lookup
    # falls back to public and finds nothing.
    engine = create_engine(settings)
    factory = create_session_factory(engine)
    try:
        async with factory() as session:
            await set_bypass_rls(session)

            pack = await ensure_pack(session, args.pack, args.pack_name)
            tenant = await ensure_tenant(session, args.slug, args.name, pack.slug)
            added = await ensure_domains(session, tenant, args.origin or [])
            user, user_created = await ensure_admin(
                session, tenant, args.admin_email, args.admin_password
            )
            # Mint keys only for a tenant that has none. Re-running after a failed
            # run is the common case, and silently handing out a second pair of
            # server keys means two credentials nobody has tracked down.
            already_issued = await existing_key_count(session, tenant)
            keys: list[tuple[str, str]] = []
            if args.no_keys:
                pass
            elif args.force_keys:
                keys = await issue_keys(
                    session, tenant, settings.api_key_hash_pepper, settings.is_production
                )
                await session.flush()

            await session.commit()

            print(f"tenant   {tenant.slug} ({tenant.id})")
            print(f"pack     {pack.slug}")
            print(f"domains  {', '.join(added) if added else 'unchanged'}")
            state = "created" if user_created else "already existed"
            print(f"admin    {user.email}  ({state})")

            if keys:
                print("\nAPI keys -- copy them now, they cannot be recovered:")
                for key_type, full_key in keys:
                    print(f"  {key_type:<13} {full_key}")
            elif args.no_keys:
                print("\nno keys issued (--no-keys)")
            else:
                print(
                    f"\nno keys issued: {already_issued} active key(s) already exist. "
                    "Pass --force-keys to mint more anyway, or revoke the old ones."
                )
    finally:
        await engine.dispose()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", required=True, help="tenant slug, lowercase and stable")
    parser.add_argument("--name", required=True, help="display name")
    parser.add_argument("--pack", default="sales", help="vertical pack slug to create or reuse")
    parser.add_argument("--pack-name", default=None, help="display name for a newly created pack")
    parser.add_argument(
        "--origin",
        action="append",
        default=[],
        help="widget origin allowlist entry; repeat for more than one",
    )
    parser.add_argument("--admin-email", required=True, help="owner account email")
    parser.add_argument("--admin-password", required=True, help="owner account password")
    parser.add_argument(
        "--no-keys",
        action="store_true",
        help="set up access without minting API keys",
    )
    parser.add_argument(
        "--force-keys",
        action="store_true",
        help="mint keys even if the tenant already has active ones",
    )
    return asyncio.run(run(parser.parse_args(argv)))


if __name__ == "__main__":
    sys.exit(main())
