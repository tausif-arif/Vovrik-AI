"""FastAPI dependencies: sessions, auth, RLS scoping, rate limiting.

Every dependency here is tenant-scoped in its transaction. That is not a convention,
it is enforced by Postgres, and the enforcement only works if the session GUCs are
set before the first statement.

The two session dependencies that matter:

- `bypass_session_dep` — platform-wide read/write, for internal-admin paths that have
  already checked the role in Python. Used by auth (a password hash must never be
  reachable through a tenant scope) and by widget key resolution (the key is what
  *establishes* the tenant, so it cannot be looked up inside a tenant scope).
- `admin_session_dep` — scoped to the caller's tenant. An internal admin keeps
  bypass, because they legitimately span tenants.

Both are generator dependencies and neither commits. Routers commit explicitly at
the point where a write is meant to have happened, so a request that fails halfway
does not persist half its work. On the way out the tenant scope is cleared, because
a pooled connection that keeps `app.tenant_id` would hand the next borrower someone
else's tenant.

Dependency caching is load-bearing: FastAPI resolves a given dependency callable once
per request, so `widget_tenant_dep` and `widget_session_dep` share one session and
one transaction. That is why both can rely on the tenant scope the other set.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.db.rls import (
    clear_bypass_rls,
    clear_tenant,
    set_bypass_rls,
    set_tenant,
    set_user,
)
from app.db.session import get_session_factory
from app.errors import ProviderUnavailable, RateLimited, Unauthorized
from app.integrations.kv import KvStore
from app.integrations.metrics import RATE_LIMITED
from app.llm.router import LLMRouter
from app.services.tenants import (
    ResolvedWidgetTenant,
    resolve_widget_tenant,
)
from app.services.tokens import AccessClaims, TokenError, access_claims_from_payload, decode_token
from app.services.widget_sessions import (
    WidgetSession,
    decode_widget_token,
    hash_visitor,
)

WIDGET_KEY_HEADER = "X-Widget-Public-Key"
IP_WINDOW_SECONDS = 60


# ---------------------------------------------------------------------------
# settings and kv
# ---------------------------------------------------------------------------


def get_settings_dep() -> Settings:
    return get_settings()


def get_kv(request: Request) -> KvStore:
    """The KV store built at startup.

    Read from app state rather than rebuilt per request: the Redis pool is
    expensive and must be shared, and a missing store means startup failed.
    """
    kv = getattr(request.app.state, "kv", None)
    if kv is None:  # pragma: no cover - guarded by startup
        raise ProviderUnavailable("key-value store is not available")
    return kv


settings_dep = Annotated[Settings, Depends(get_settings_dep)]


# ---------------------------------------------------------------------------
# claims
# ---------------------------------------------------------------------------


def _bearer(request: Request) -> str:
    """The bearer token, or "" when there is not one.

    Read from the Authorization header for both access and widget tokens. They
    share the header and are told apart by issuer, which is set on decode.
    """
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        return ""
    return header[7:].strip()


async def get_claims(request: Request, settings: settings_dep) -> AccessClaims:
    """Decode the access token. Never touches the database.

    `/auth/me` depends on this and nothing else, because the admin shell calls it on
    every page load; membership changes taking effect on the next refresh is the
    right trade for a 30 minute token.
    """
    token = _bearer(request)
    if not token:
        raise Unauthorized("an access token is required")
    try:
        payload = decode_token(settings, token, "access")
        return access_claims_from_payload(payload)
    except TokenError as exc:
        # Unreachable as an unhandled 500: a malformed token is a client error.
        raise Unauthorized(str(exc)) from exc


claims_dep = Annotated[AccessClaims, Depends(get_claims)]


# ---------------------------------------------------------------------------
# sessions
# ---------------------------------------------------------------------------


@asynccontextmanager
async def _session() -> AsyncIterator[AsyncSession]:
    """One session per request, always returned with no scope attached."""
    async with get_session_factory()() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            # A connection returning to the pool with `app.tenant_id` still set is
            # how one tenant's rows end up in another tenant's response. Cheap to
            # prevent, impossible to detect later.
            await session.rollback()
            await clear_tenant(session)


async def get_bypass_session() -> AsyncIterator[AsyncSession]:
    """Session with platform-wide access. Internal-admin and key-resolution paths."""
    async with _session() as session:
        await set_bypass_rls(session)
        yield session


async def get_admin_session(
    claims: AccessClaims = Depends(get_claims),
) -> AsyncIterator[AsyncSession]:
    """Session scoped to the caller's tenant.

    An internal admin keeps bypass: spanning tenants is their job. A tenant-scoped
    user gets exactly their tenant, which is what every admin API query assumes.
    """
    async with _session() as session:
        if claims.is_internal_admin:
            await set_bypass_rls(session)
        elif claims.tenant_id is not None:
            # Narrow rather than add: a caller cannot smuggle in a wider scope.
            await clear_bypass_rls(session)
            await set_tenant(session, str(claims.tenant_id))
            await set_user(session, str(claims.user_id))
        else:
            # Valid token, no tenant. Internal tooling only; refuse rather than
            # leave the session unscoped, where policies would read as "no tenant".
            raise Unauthorized("this token carries no tenant scope")
        yield session


bypass_session_dep = Annotated[AsyncSession, Depends(get_bypass_session)]
admin_session_dep = Annotated[AsyncSession, Depends(get_admin_session)]


# ---------------------------------------------------------------------------
# widget
# ---------------------------------------------------------------------------


async def get_widget_tenant(
    request: Request,
    session: bypass_session_dep,
    settings: settings_dep,
) -> ResolvedWidgetTenant:
    """Verify the widget key and scope the transaction to the tenant it belongs to.

    Order matters and is the whole point of this function. The key lookup runs with
    bypass because the key is what identifies the tenant — inside a tenant scope
    there is nothing to scope by yet, and the lookup would find nothing. Only after
    the tenant is known is bypass dropped, so every later statement in this request
    is limited to that one tenant by Postgres rather than by our own WHERE clauses.
    """
    resolved = await resolve_widget_tenant(
        settings,
        session,
        request.headers.get(WIDGET_KEY_HEADER),
        request.headers.get("origin"),
    )
    await clear_bypass_rls(session)
    await set_tenant(session, str(resolved.tenant_id))
    return resolved


widget_tenant_dep = Annotated[ResolvedWidgetTenant, Depends(get_widget_tenant)]


async def get_widget_session(
    request: Request,
    resolved: widget_tenant_dep,
    settings: settings_dep,
) -> WidgetSession:
    """Decode the widget session token and prove it matches the key's tenant.

    The tenant comparison is the point. Without it, a valid session token from
    tenant A works against tenant B's key, and the caller reads B's configuration
    while believing they are A's visitor. Both values are attacker-supplied, so
    checking one against the other is the only thing that makes either meaningful.
    """
    token = _bearer(request)
    if not token:
        raise Unauthorized("a widget session token is required")
    widget_session = decode_widget_token(settings, token)
    if widget_session.tenant_id != resolved.tenant_id:
        raise Unauthorized("widget session token does not belong to this tenant")
    return widget_session


widget_session_dep = Annotated[WidgetSession, Depends(get_widget_session)]


# ---------------------------------------------------------------------------
# rate limiting
# ---------------------------------------------------------------------------


async def limit_per_ip(request: Request, settings: settings_dep) -> None:
    """Per-IP request cap, applied to the public widget routes.

    The bucket key is a salted hash of the IP, not the address. Redis keys are
    readable by anyone with access to the instance and are routinely dumped into
    logs, and an IP address is personal data that does not need to be there.
    """
    ip = request.client.host if request.client else None
    limiter = getattr(request.app.state, "rate_limiter", None)
    if limiter is None:  # pragma: no cover - guarded by startup
        raise ProviderUnavailable("rate limiter is not available")

    fingerprint = hash_visitor(ip, None, settings.visitor_hash_salt)
    allowed, _count, retry_after = await limiter.check(
        f"rl:ip:{fingerprint}", settings.rate_limit_per_ip_per_min
    )
    if not allowed:
        RATE_LIMITED.labels(scope="ip").inc()
        raise RateLimited(
            f"too many requests; retry in {retry_after}s",
            headers={"Retry-After": str(retry_after)},
        )


# ---------------------------------------------------------------------------
# llm
# ---------------------------------------------------------------------------


def get_llm_router(request: Request) -> LLMRouter:
    """The router built at startup.

    Read from app state rather than constructed here: the clients hold connection
    pools, and a router built per request would open a pool per request and never
    close it. Startup also owns closing them.
    """
    router = getattr(request.app.state, "llm_router", None)
    if router is None:  # pragma: no cover - guarded by startup
        raise ProviderUnavailable("llm router is not available")
    return router


llm_router_dep = Annotated[LLMRouter, Depends(get_llm_router)]
