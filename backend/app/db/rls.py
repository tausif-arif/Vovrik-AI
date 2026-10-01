"""Row Level Security helpers.

The application sets two session GUCs and Postgres does the rest:

    SET LOCAL app.tenant_id = '<uuid>'   -- tenant scope for this transaction
    SET LOCAL app.user_id  = '<uuid>'    -- authenticated admin, used by a few policies

We issue them through `SELECT set_config(...)`, which is a normal ORM
expression, so no SQL strings are needed anywhere in the app.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

TENANT_SETTING = "app.tenant_id"
USER_SETTING = "app.user_id"
BYPASS_SETTING = "app.bypass_rls"


async def set_tenant(session: AsyncSession, tenant_id: str) -> None:
    """Scope every statement in this transaction to one tenant."""
    await session.execute(
        select(func.set_config(TENANT_SETTING, tenant_id, True))
    )


async def set_user(session: AsyncSession, user_id: str) -> None:
    """Record the authenticated admin for policies that need it."""
    await session.execute(select(func.set_config(USER_SETTING, user_id, True)))


async def set_bypass_rls(session: AsyncSession) -> None:
    """Platform-wide access. Only for internal-admin paths that already
    checked the role in Python; never reachable from a widget request."""
    await session.execute(select(func.set_config(BYPASS_SETTING, "on", True)))


async def clear_bypass_rls(session: AsyncSession) -> None:
    """Drop platform-wide access while keeping the tenant scope.

    This exists because "turn bypass on, look something up, then narrow" is the
    natural shape of a request, and forgetting the narrowing step is silent: the
    request keeps working while reading every tenant's rows. The narrowing step
    should be impossible to skip, so it gets its own function rather than a
    hand-written `set_config` at each call site.
    """
    await session.execute(select(func.set_config(BYPASS_SETTING, "", True)))


async def clear_tenant(session: AsyncSession) -> None:
    """Drop the tenant scope. Required before a connection returns to the pool,
    otherwise the next borrower inherits someone else's tenant."""
    await session.execute(select(func.set_config(TENANT_SETTING, "", True)))
    await session.execute(select(func.set_config(USER_SETTING, "", True)))
    await session.execute(select(func.set_config(BYPASS_SETTING, "", True)))
