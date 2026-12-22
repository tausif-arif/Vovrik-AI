"""Authentication and session management HTTP routes."""

from __future__ import annotations

import uuid
from typing import Sequence

from fastapi import APIRouter, Cookie, Request, Response

from app.api.deps import bypass_session_dep, claims_dep, get_kv, settings_dep
from app.errors import Unauthorized
from app.features.auth.repository import AuthRepository
from app.features.auth.schemas import (
    ChangePasswordRequest,
    CreateTenantRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    MeResponse,
    RefreshRequest,
    ResetPasswordRequest,
    ResetPasswordResponse,
    SessionResponse,
    SignupOtpResponse,
    SignupRequest,
    SwitchTenantRequest,
    TenantResponse,
    VerifySignupOtpRequest,
)
from app.features.auth.service import (
    AuthResult,
    AuthService,
    _brand_colour,
    slugify_tenant_name,
)
from app.integrations.kv import KvStore
from app.models.tenant import Tenant
from app.services.tokens import AccessClaims

router = APIRouter(prefix="/v1/auth", tags=["auth"])

REFRESH_COOKIE = "sa_refresh"


def _client_ip_hash(request: Request, salt: str) -> str | None:
    """Hash the client IP so a session record can be correlated without storing an address."""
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


def _session_response(result: AuthResult) -> SessionResponse:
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


@router.post("/signup/request-otp", response_model=SignupOtpResponse)
async def signup_request_otp_endpoint(
    payload: SignupRequest,
    request: Request,
    session: bypass_session_dep,
    settings: settings_dep,
) -> SignupOtpResponse:
    """Send a 6-digit email verification code before creating the account."""
    kv: KvStore = get_kv(request)
    service = AuthService(session)
    data = await service.request_signup_otp(
        kv=kv,
        settings=settings,
        email=payload.email,
        password=payload.password,
        tenant_name=payload.tenant_name,
        tenant_slug=payload.tenant_slug,
        display_name=payload.display_name,
        accepted_terms=payload.accepted_terms,
        vertical_pack_slug=payload.vertical_pack or payload.business_type,
        brand_color=payload.brand_color,
    )
    return SignupOtpResponse(**data)


@router.post("/signup/verify-otp", response_model=SessionResponse)
async def signup_verify_otp_endpoint(
    request: Request,
    response: Response,
    payload: VerifySignupOtpRequest,
    session: bypass_session_dep,
    settings: settings_dep,
) -> SessionResponse:
    """Verify the email OTP, provision the tenant and owner user, and sign in."""
    kv: KvStore = get_kv(request)
    service = AuthService(session)
    result = await service.verify_signup_otp(
        kv=kv,
        settings=settings,
        email=payload.email,
        code=payload.code,
        user_agent=request.headers.get("user-agent"),
        ip_hash=_client_ip_hash(request, settings.visitor_hash_salt),
    )
    await session.commit()

    _set_refresh_cookie(
        response,
        result.refresh_token,
        settings.refresh_token_ttl_days * 86400,
        settings.is_production,
    )
    return _session_response(result)


@router.post("/signup", response_model=SessionResponse)
async def signup_endpoint(
    request: Request,
    response: Response,
    payload: SignupRequest,
    session: bypass_session_dep,
    settings: settings_dep,
) -> SessionResponse:
    """Create an account, provision tenant, and sign in immediately."""
    kv: KvStore = get_kv(request)
    service = AuthService(session)
    result = await service.signup(
        kv=kv,
        settings=settings,
        email=payload.email,
        password=payload.password,
        tenant_name=payload.tenant_name,
        tenant_slug=payload.tenant_slug,
        display_name=payload.display_name,
        accepted_terms=payload.accepted_terms,
        vertical_pack_slug=payload.vertical_pack or payload.business_type,
        brand_color=payload.brand_color,
        user_agent=request.headers.get("user-agent"),
        ip_hash=_client_ip_hash(request, settings.visitor_hash_salt),
    )
    await session.commit()

    _set_refresh_cookie(
        response,
        result.refresh_token,
        settings.refresh_token_ttl_days * 86400,
        settings.is_production,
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
    service = AuthService(session)
    result = await service.login(
        settings=settings,
        kv=kv,
        email=payload.email,
        password=payload.password,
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
    """Rotate a refresh token."""
    token = payload.refresh_token or sa_refresh
    if not token:
        raise Unauthorized("a refresh token is required")

    kv: KvStore = get_kv(request)
    service = AuthService(session)
    result = await service.refresh(
        settings=settings,
        kv=kv,
        presented_token=token,
        user_agent=request.headers.get("user-agent"),
        ip_hash=_client_ip_hash(request, settings.visitor_hash_salt),
    )
    await session.commit()

    max_age = settings.refresh_token_ttl_days * 86400
    _set_refresh_cookie(response, result.refresh_token, max_age, settings.is_production)
    return _session_response(result)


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

    service = AuthService(session)
    result = await service.switch_tenant(
        settings=settings,
        presented_token=sa_refresh,
        new_tenant_id=payload.tenant_id,
        user_agent=request.headers.get("user-agent"),
        ip_hash=_client_ip_hash(request, settings.visitor_hash_salt),
    )
    await session.commit()

    max_age = settings.refresh_token_ttl_days * 86400
    _set_refresh_cookie(response, result.refresh_token, max_age, settings.is_production)
    return _session_response(result)


@router.post("/logout", status_code=204)
async def post_logout(
    response: Response,
    session: bypass_session_dep,
    sa_refresh: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
    payload: RefreshRequest | None = None,
) -> Response:
    """Revoke the refresh token and clear the cookie."""
    token = (payload.refresh_token if payload else None) or sa_refresh
    if token:
        service = AuthService(session)
        await service.logout(token)
        await session.commit()

    response.delete_cookie(REFRESH_COOKIE, path="/v1/auth")
    response.status_code = 204
    return response


@router.get("/my-tenants", response_model=list[TenantResponse])
async def get_my_tenants(
    session: bypass_session_dep,
    claims: claims_dep,
) -> list[TenantResponse]:
    """List all tenants this user belongs to."""
    repo = AuthRepository(session)
    rows = await repo.get_user_memberships(claims.user_id)
    return [
        TenantResponse(id=row[0], name=row[1], slug=row[2], role=row[3])
        for row in rows
    ]


@router.post("/my-tenants", response_model=TenantResponse)
async def post_create_tenant(
    payload: CreateTenantRequest,
    session: bypass_session_dep,
    claims: claims_dep,
    settings: settings_dep,
) -> TenantResponse:
    """Create a new tenant (agent workspace) for the current user."""
    from app.models.tenant import TenantDomain
    from app.services.tenants import normalise_origin

    repo = AuthRepository(session)
    slug = slugify_tenant_name(payload.tenant_name).strip().lower()
    taken = await repo.get_tenant_by_slug(slug)
    if taken is not None:
        slug = f"{slug}-{str(uuid.uuid4())[:8]}"

    tenant_settings = {
        "business_name": payload.tenant_name.strip(),
        "greeting": f"Hi! Ask {payload.tenant_name.strip()} anything about our products and services.",
        "tone": "friendly and helpful",
        "languages": ["en"],
        "chips": [],
        "actions": [],
        "brand_color": _brand_colour(None),
    }

    new_tenant = await repo.create_tenant(
        slug=slug,
        name=payload.tenant_name.strip(),
        vertical_pack_slug="sales",
        settings=tenant_settings,
    )

    await repo.create_membership(claims.user_id, new_tenant.id, role="owner")
    for admin_origin in settings.cors_default_origins:
        norm_admin = normalise_origin(admin_origin)
        if norm_admin:
            session.add(
                TenantDomain(
                    tenant_id=new_tenant.id,
                    origin=norm_admin,
                    is_widget_origin=True,
                    is_admin_origin=True,
                )
            )
    await session.commit()

    return TenantResponse(
        id=new_tenant.id,
        name=new_tenant.name,
        slug=new_tenant.slug,
        role="owner",
    )


@router.get("/me", response_model=MeResponse)
async def get_me(
    claims: claims_dep,
) -> MeResponse:
    """Who am I? Reads only the JWT access token, never costs a DB query."""
    return MeResponse(
        user_id=claims.user_id,
        email=claims.email,
        tenant_id=claims.tenant_id,
        role=claims.role,
        is_internal_admin=claims.is_internal_admin,
    )


@router.post("/change-password", status_code=204)
async def post_change_password(
    payload: ChangePasswordRequest,
    session: bypass_session_dep,
    claims: claims_dep,
) -> Response:
    """Change current user's password. Revokes every existing session."""
    service = AuthService(session)
    user = await service.get_user(claims.user_id)
    await service.change_password(user, payload.current_password, payload.new_password)
    await session.commit()
    return Response(status_code=204)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def post_forgot_password(
    request: Request,
    payload: ForgotPasswordRequest,
    session: bypass_session_dep,
    settings: settings_dep,
) -> ForgotPasswordResponse:
    """Request a password reset email (enumeration-safe)."""
    kv: KvStore = get_kv(request)
    service = AuthService(session)
    await service.request_password_reset(
        settings=settings,
        kv=kv,
        email=payload.email,
        frontend_origin=request.headers.get("origin"),
    )
    await session.commit()
    return ForgotPasswordResponse(
        status="ok",
        message="If an account exists for that email, we sent password reset instructions.",
    )


@router.post("/reset-password", response_model=ResetPasswordResponse)
async def post_reset_password(
    payload: ResetPasswordRequest,
    session: bypass_session_dep,
    settings: settings_dep,
) -> ResetPasswordResponse:
    """Verify a single-use password reset token and update the password."""
    service = AuthService(session)
    await service.reset_password(
        settings=settings,
        token=payload.token,
        new_password=payload.new_password,
    )
    await session.commit()
    return ResetPasswordResponse(
        status="ok",
        message="Your password has been updated. Please log in with your new password.",
    )
