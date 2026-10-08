"""Admin authentication endpoints.

Re-exported from app.features.auth.routes for backward compatibility.
"""

from __future__ import annotations

from app.features.auth.routes import (
    REFRESH_COOKIE,
    ChangePasswordRequest,
    CreateTenantRequest,
    LoginRequest,
    MeResponse,
    RefreshRequest,
    SessionResponse,
    SignupRequest,
    SwitchTenantRequest,
    TenantResponse,
    _brand_colour,
    _client_ip_hash,
    _session_response,
    _set_refresh_cookie,
    router,
    slugify_tenant_name,
)

__all__ = [
    "REFRESH_COOKIE",
    "ChangePasswordRequest",
    "CreateTenantRequest",
    "LoginRequest",
    "MeResponse",
    "RefreshRequest",
    "SessionResponse",
    "SignupRequest",
    "SwitchTenantRequest",
    "TenantResponse",
    "_brand_colour",
    "_client_ip_hash",
    "_session_response",
    "_set_refresh_cookie",
    "router",
    "slugify_tenant_name",
]
