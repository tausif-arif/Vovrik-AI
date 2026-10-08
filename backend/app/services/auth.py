"""Admin login, refresh, logout service.

Re-exported from app.features.auth.service for backward compatibility.
"""

from __future__ import annotations

from app.features.auth.service import (
    DUMMY_HASH,
    AuthResult,
    AuthService,
    change_password,
    current_claims,
    get_user,
    hash_refresh_token,
    login,
    logout,
    new_refresh_token,
    refresh,
    signup,
    slugify_tenant_name,
)

__all__ = [
    "DUMMY_HASH",
    "AuthResult",
    "AuthService",
    "change_password",
    "current_claims",
    "get_user",
    "hash_refresh_token",
    "login",
    "logout",
    "new_refresh_token",
    "refresh",
    "signup",
    "slugify_tenant_name",
]
