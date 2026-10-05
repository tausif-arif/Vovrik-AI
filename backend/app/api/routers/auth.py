"""Admin authentication endpoints.

Small by design: login, refresh, logout, me, change password. Everything else in
the admin API arrives in P1.

Notes:

- These endpoints run on the bypass session rather than the tenant-scoped one.
  Authentication happens before any tenant is known, and the tables involved
  (`user`, `refresh_token`) have no `tenant_id` to scope by: `user` is guarded by
  `app.bypass_rls()` alone, because a password hash must never be reachable
  through a tenant scope. A scoped session here would find zero rows and report
  every login attempt as invalid credentials.
- The access token is returned in the body. The refresh token is returned in the
  body too (for non-browser clients) *and* set as an HttpOnly cookie, because
  the Next.js BFF needs the cookie path. Both are supported so the API is
  usable from a script as well as from a browser.
"""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Cookie, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.api.deps import bypass_session_dep, claims_dep, get_kv, settings_dep
from app.errors import Unauthorized
from app.integrations.kv import KvStore
from app.services.auth import (
    change_password,
    current_claims,
    login,
    logout,
    refresh,
    signup,
)
from app.services.tokens import AccessClaims

router = APIRouter(prefix="/v1/auth", tags=["auth"])

REFRESH_COOKIE = "sa_refresh"


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: EmailStr
    password: str = Field(min_length=1, max_length=1024)
    tenant_id: uuid.UUID | None = None


class SignupRequest(BaseModel):
    """Create a tenant and its first owner.

    A signup is not just a user row: it provisions a tenant, joins the user to it as
    owner, and records the accepted terms. All of it in one transaction, because a
    half-provisioned tenant is an orphan nobody can delete and nobody owns.
    """

    model_config = ConfigDict(extra="ignore")

    email: EmailStr
    password: str = Field(min_length=10, max_length=1024)
    tenant_name: str = Field(min_length=1, max_length=200)
    tenant_slug: str | None = Field(default=None, min_length=2, max_length=64)
    display_name: str | None = Field(default=None, max_length=200)
    # The industry decides the agent's guardrails, so it is part of creating the account
    # rather than a later settings change. Validated against the packs that have a prompt
    # layer loaded; anything else is rejected by the service.
    vertical_pack: Literal["tourism", "steel", "medical", "sales"] = "sales"
    brand_color: str | None = Field(default=None, max_length=7)
    accepted_terms: bool


class SessionResponse(BaseModel):
    access_token: str
    expires_at: str
    refresh_token: str
    refresh_expires_at: str
    user: dict[str, object]


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    refresh_token: str | None = None


def _client_ip_hash(request: Request, salt: str) -> str | None:
    """Hash the client IP so a session record can be correlated without storing
    an address."""
    if not request.client:
        return None
    from app.services.widget_sessions import hash_visitor

    return hash_visitor(request.client.host, request.headers.get("user-agent"), salt)[:32]


def _set_refresh_cookie(response: Response, token: str, max_age: int, secure: bool) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/v1/auth",
    )


def _session_response(result) -> SessionResponse:
    return SessionResponse(
        access_token=result.access_token,
        expires_at=result.access_expires_at.isoformat(),
        refresh_token=result.refresh_token,
        refresh_expires_at=result.refresh_expires_at.isoformat(),
        user={
            "user_id": str(result.claims.user_id),
            "email": result.claims.email,
            "tenant_id": str(result.claims.tenant_id) if result.claims.tenant_id else None,
            "role": result.claims.role,
            "is_internal_admin": result.claims.is_internal_admin,
        },
    )


@router.post("/signup", response_model=SessionResponse)
async def signup_endpoint(
    request: Request,
    response: Response,
    payload: SignupRequest,
    session: bypass_session_dep,
    settings: settings_dep,
) -> SessionResponse:
    """Create an account and sign in immediately.

    Returns a session rather than requiring a second call to /login: the caller has
    just proven they control the email by completing the flow, and making them
    re-enter the password to get a token is pure friction.
    """
    kv: KvStore = get_kv(request)
    result = await signup(
        session,
        kv,
        settings,
        email=payload.email,
        password=payload.password,
        tenant_name=payload.tenant_name,
        tenant_slug=payload.tenant_slug,
        display_name=payload.display_name,
        accepted_terms=payload.accepted_terms,
        vertical_pack_slug=payload.vertical_pack,
        brand_color=payload.brand_color,
    )
    await session.commit()

    _set_refresh_cookie(
        response,
        result.refresh_token,
        settings.refresh_token_ttl_days * 86400,
        settings.cookie_secure,
    )
    return _session_response(result)


@router.post("/login", response_model=SessionResponse)
async def post_login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    session: bypass_session_dep,
    settings: settings_dep,
) -> SessionResponse:
    """Log in with email and password."""
    kv: KvStore = get_kv(request)
    result = await login(
        settings=settings,
        session=session,
        kv=kv,
        email=payload.email,
        password=payload.password,
        tenant_id=payload.tenant_id,
        user_agent=request.headers.get("user-agent"),
        ip_hash=_client_ip_hash(request, settings.visitor_hash_salt),
    )
    await session.commit()

    max_age = settings.refresh_token_ttl_days * 86400
    _set_refresh_cookie(response, result.refresh_token, max_age, settings.is_production)
    return _session_response(result)


@router.post("/refresh", response_model=SessionResponse)
async def post_refresh(
    request: Request,
    response: Response,
    payload: RefreshRequest,
    session: bypass_session_dep,
    settings: settings_dep,
    sa_refresh: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
) -> SessionResponse:
    """Rotate a refresh token.

    The cookie is used when the body has no token, which is how the browser BFF
    flow works. Either source is accepted so the same endpoint serves both a
    cookie-bearing browser and a script.
    """
    token = payload.refresh_token or sa_refresh
    if not token:
        raise Unauthorized("a refresh token is required")

    kv: KvStore = get_kv(request)
    result = await refresh(
        settings=settings,
        session=session,
        kv=kv,
        presented_token=token,
        user_agent=request.headers.get("user-agent"),
        ip_hash=_client_ip_hash(request, settings.visitor_hash_salt),
    )
    await session.commit()

    max_age = settings.refresh_token_ttl_days * 86400
    _set_refresh_cookie(response, result.refresh_token, max_age, settings.is_production)
    return _session_response(result)


class SwitchTenantRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    tenant_id: uuid.UUID


@router.post("/switch", response_model=SessionResponse)
async def post_switch(
    request: Request,
    response: Response,
    payload: SwitchTenantRequest,
    session: bypass_session_dep,
    settings: settings_dep,
    sa_refresh: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
) -> SessionResponse:
    """Switch context to a different tenant without re-entering password."""
    if not sa_refresh:
        raise Unauthorized("a refresh token is required")

    from app.models.tenant import RefreshToken
    from app.models.identity import Membership, User

    token_hash = hash_refresh_token(sa_refresh)
    result = await session.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    stored = result.scalar_one_or_none()
    if stored is None or stored.revoked_at is not None or stored.expires_at <= datetime.now(UTC):
        raise Unauthorized("invalid session")

    user_result = await session.execute(select(User).where(User.id == stored.user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise Unauthorized("account is not usable")

    membership = await session.execute(
        select(Membership).where(
            Membership.user_id == user.id, Membership.tenant_id == payload.tenant_id
        )
    )
    row = membership.scalar_one_or_none()
    if row is None and not user.is_internal_admin:
        raise Unauthorized("membership no longer exists or access denied")
    
    role = row.role if row else None

    # Revoke old session and issue new one for the new tenant
    stored.revoked_at = datetime.now(UTC)
    
    auth_result = await _issue_session(
        settings,
        session,
        user,
        payload.tenant_id,
        role,
        request.headers.get("user-agent"),
        _client_ip_hash(request, settings.visitor_hash_salt),
        family_id=stored.family_id,
    )
    await session.commit()
    
    max_age = settings.refresh_token_ttl_days * 86400
    _set_refresh_cookie(response, auth_result.refresh_token, max_age, settings.is_production)
    return _session_response(auth_result)


@router.post("/logout", status_code=204)
async def post_logout(
    request: Request,
    response: Response,
    session: bypass_session_dep,
    sa_refresh: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
    payload: RefreshRequest | None = None,
) -> Response:
    """Revoke the refresh token and clear the cookie.

    Two things that previously made this a no-op in practice:

    - The body was declared as a required `RefreshRequest`, so a browser logout that
      carries only the cookie was rejected with 422 before this function ran. The
      cookie is the normal path and must work alone, hence the optional body.
    - The cookie was deleted on the injected `response` and then a *fresh*
      `Response(status_code=204)` was returned, discarding the `Set-Cookie` header.
      The token was revoked server-side but the browser kept its cookie and silently
      logged back in on the next refresh.
    """
    token = (payload.refresh_token if payload else None) or sa_refresh
    if token:
        await logout(session, token)
        await session.commit()

    # Deletion must match the path used when setting it, or the browser keeps it.
    response.delete_cookie(REFRESH_COOKIE, path="/v1/auth")
    response.status_code = 204
    return response


class MeResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    tenant_id: uuid.UUID | None
    role: str | None
    is_internal_admin: bool


class TenantResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    role: str


@router.get("/my-tenants", response_model=list[TenantResponse])
async def get_my_tenants(
    session: bypass_session_dep,
    claims: claims_dep,
) -> list[TenantResponse]:
    """List all tenants this user belongs to."""
    from app.models.identity import Membership
    from app.models.tenant import Tenant
    
    stmt = (
        select(Tenant.id, Tenant.name, Tenant.slug, Membership.role)
        .join(Membership, Membership.tenant_id == Tenant.id)
        .where(Membership.user_id == claims.user_id)
        .order_by(Tenant.name)
    )
    result = await session.execute(stmt)
    rows = result.all()
    
    return [
        TenantResponse(id=row.id, name=row.name, slug=row.slug, role=row.role)
        for row in rows
    ]


class CreateTenantRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    tenant_name: str = Field(min_length=1, max_length=200)


@router.post("/my-tenants", response_model=TenantResponse)
async def post_create_tenant(
    payload: CreateTenantRequest,
    session: bypass_session_dep,
    claims: claims_dep,
) -> TenantResponse:
    """Create a new tenant (agent workspace) for the current user."""
    from app.models.identity import Membership
    from app.models.tenant import Tenant
    from app.api.routers.auth import slugify_tenant_name, _brand_colour

    slug = slugify_tenant_name(payload.tenant_name).strip().lower()
    taken = await session.execute(select(Tenant).where(Tenant.slug == slug))
    if taken.scalar_one_or_none() is not None:
        slug = f"{slug}-{str(uuid.uuid4())[:8]}"

    tenant_settings = {
        "business_name": payload.tenant_name.strip(),
        "greeting": f"Hi! Ask {payload.tenant_name.strip()} anything about our products and services.",
        "tone": "friendly and helpful",
        "languages": ["en"],
        "chips": [],
        "actions": [{"id": "call_us", "label": "Call us", "kind": "phone", "value": ""}],
        "brand_color": _brand_colour(None),
    }

    new_tenant = Tenant(
        id=uuid.uuid4(),
        slug=slug,
        name=payload.tenant_name.strip(),
        vertical_pack_slug="sales",
        status="active",
        settings=tenant_settings,
    )
    session.add(new_tenant)
    await session.flush()

    session.add(Membership(user_id=claims.user_id, tenant_id=new_tenant.id, role="owner"))
    await session.commit()

    return TenantResponse(
        id=new_tenant.id,
        name=new_tenant.name,
        slug=new_tenant.slug,
        role="owner"
    )


@router.get("/me", response_model=MeResponse)
async def get_me(
    request: Request,
    settings: settings_dep,
    _: claims_dep,
) -> MeResponse:
    """Who am I? Reads only the token, never the database.

    Cheap on purpose: the admin shell calls it on every page load to decide what
    to render, so it should not cost a query. Membership changes take effect on
    the next refresh, which is the right trade for a 30 minute access token.
    """
    claims: AccessClaims = await current_claims(
        settings, request.headers.get("authorization", "")[7:].strip()
    )
    return MeResponse(
        user_id=claims.user_id,
        email=claims.email,
        tenant_id=claims.tenant_id,
        role=claims.role,
        is_internal_admin=claims.is_internal_admin,
    )


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=1024)


@router.post("/change-password", status_code=204)
async def post_change_password(
    payload: ChangePasswordRequest,
    session: bypass_session_dep,
    claims: claims_dep,
) -> Response:
    """Change your own password. Revokes every refresh token for the user."""
    from app.services.auth import get_user

    user = await get_user(session, claims.user_id)
    await change_password(session, user, payload.current_password, payload.new_password)
    await session.commit()
    return Response(status_code=204)
