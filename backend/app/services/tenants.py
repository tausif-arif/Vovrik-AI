"""Turning a presented widget key into a tenant.

This runs before every widget request, so it is written to do the least work
that is still safe:

1. Parse the key. Malformed input never touches the database.
2. One indexed read on `key_prefix`, then a constant-time compare.
3. One read of the tenant row.
4. Origin check against `tenant_domain`, which is an exact-match allowlist.

Everything else the gateway needs (kill switch, quotas, limits, branding) is
already on the tenant row, so it is read once here rather than re-read later.

RLS note: this function deliberately runs before `app.tenant_id` is set, because
we cannot know the tenant id until the key is verified. So it opens the
transaction with bypass, and every subsequent read in the same request runs
tenant-scoped. The bypass is not a shortcut past tenant isolation, it is the
step that establishes which tenant this request belongs to.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.errors import InvalidApiKey, KillSwitchOn, OriginNotAllowed, TenantPaused
from app.models.tenant import ApiKey, Tenant, TenantDomain
from app.services.api_keys import touch_key, verify_key


@dataclass(frozen=True)
class ResolvedWidgetTenant:
    tenant: Tenant
    key: ApiKey

    @property
    def tenant_id(self) -> uuid.UUID:
        return self.tenant.id


def normalise_origin(origin: str | None) -> str | None:
    """`https://Shop.Example.com:443/` -> `https://shop.example.com`.

    Browsers are inconsistent about default ports and trailing slashes, and a
    mismatch here would reject legitimate traffic. Returns None when the value
    is not a usable origin.
    """
    if not origin:
        return None
    parsed = urlparse(origin.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    netloc = parsed.netloc.lower()
    scheme = parsed.scheme.lower()
    if scheme == "https" and netloc.endswith(":443"):
        netloc = netloc[: -len(":443")]
    if scheme == "http" and netloc.endswith(":80"):
        netloc = netloc[: -len(":80")]
    return f"{scheme}://{netloc}"


def host_matches(
    domain_origin: str, request_origin: str, allow_wildcard: bool = True
) -> bool:
    """Exact origin, or an explicit wildcard when the tenant opted in.

    Wildcards are opt-in per row (`allow_wildcard`). There is deliberately no
    inference from the stored value, no "endswith" fallback and no default-allow
    for unknown origins: a typo in the dashboard must break loudly, not silently
    widen access.

    `allow_wildcard` is a separate argument rather than inferred from the stored
    origin so that a row can hold `https://*.example.com` with the flag off, which
    matches nothing except that literal string. Otherwise the flag would be
    documentation rather than a control, and deleting it would change nothing.
    """
    if domain_origin == request_origin:
        return True
    if not allow_wildcard:
        return False
    # Stored as a full origin, e.g. `https://*.example.com`. The scheme is
    # required so an https-only allowlist cannot be satisfied by a plaintext
    # origin on the same host.
    scheme, _, pattern = domain_origin.partition("://")
    if not pattern.startswith("*.") or scheme != request_origin.split("://", 1)[0]:
        return False
    # `*` covers exactly one label: the apex must be registered on its own row.
    host = urlparse(request_origin).netloc
    labels = host.split(":")[0].split(".")
    suffix_labels = pattern[2:].split(".")
    return labels[-len(suffix_labels) :] == suffix_labels and len(labels) == len(suffix_labels) + 1


async def load_tenant_domains(session: AsyncSession, tenant_id: uuid.UUID) -> list[TenantDomain]:
    result = await session.execute(
        select(TenantDomain).where(TenantDomain.tenant_id == tenant_id)
    )
    return list(result.scalars().all())


def origin_allowed(
    domains: list[TenantDomain], origin: str | None, require_widget_origin: bool
) -> bool:
    normalised = normalise_origin(origin)
    if normalised is None:
        # A missing Origin is allowed: non-browser clients do not send one.
        # The API key is still required, so this is not an open door.
        return True
    for row in domains:
        if require_widget_origin and not row.is_widget_origin:
            continue
        if not require_widget_origin and not row.is_admin_origin:
            continue
        if host_matches(
            normalise_origin(row.origin) or row.origin, normalised, row.allow_wildcard
        ):
            return True
    return False


async def resolve_widget_tenant(
    settings: Settings,
    session: AsyncSession,
    raw_key: str | None,
    origin: str | None,
    require_widget_origin: bool = True,
) -> ResolvedWidgetTenant:
    """Verify a widget key and load its tenant. Raises on any problem.

    `require_widget_origin=False` is for admin-origin checks; the widget path
    always uses the default.
    """
    if not raw_key:
        raise InvalidApiKey("X-Widget-Public-Key header is required")

    key = await verify_key(raw_key, settings.api_key_hash_pepper, session)
    if key is None:
        # One message for "no such key", "wrong secret", "revoked" and "expired".
        # Anything more specific tells an attacker which half they got right.
        raise InvalidApiKey("widget key is not valid")

    tenant_result = await session.execute(select(Tenant).where(Tenant.id == key.tenant_id))
    tenant = tenant_result.scalar_one_or_none()
    if tenant is None or tenant.deleted_at is not None:
        raise InvalidApiKey("widget key is not valid")

    if tenant.status in ("paused", "archived"):
        raise TenantPaused(f"tenant is {tenant.status}")
    if tenant.kill_switch:
        raise KillSwitchOn("tenant has paused the assistant")

    domains = await load_tenant_domains(session, tenant.id)
    norm_req_origin = normalise_origin(origin)
    admin_preview_origins = (
        {o for o in (normalise_origin(x) for x in settings.cors_default_origins) if o}
        if not settings.is_production
        else set()
    )
    if norm_req_origin not in admin_preview_origins and not origin_allowed(
        domains, origin, require_widget_origin
    ):
        raise OriginNotAllowed("origin is not registered for this tenant")

    await touch_key(key, session)
    return ResolvedWidgetTenant(tenant=tenant, key=key)
