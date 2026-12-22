"""Pydantic request and response schemas for authentication."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: EmailStr
    password: str = Field(min_length=1, max_length=1024)


class SignupRequest(BaseModel):
    """Create a tenant and its first owner."""

    model_config = ConfigDict(extra="ignore")

    email: EmailStr
    password: str = Field(min_length=10, max_length=1024)
    tenant_name: str = Field(min_length=1, max_length=200)
    tenant_slug: str | None = Field(default=None, min_length=2, max_length=64)
    display_name: str | None = Field(default=None, max_length=200)
    vertical_pack: str | None = None
    business_type: str | None = None
    brand_color: str | None = Field(default=None, max_length=7)
    accepted_terms: bool


class SignupOtpResponse(BaseModel):
    """Result returned after sending a signup OTP verification email."""

    email: str
    expires_in: int
    resend_in: int


class VerifySignupOtpRequest(BaseModel):
    """Verify the 6-digit email OTP to finalize account & workspace creation."""

    model_config = ConfigDict(extra="ignore")

    email: EmailStr
    code: str = Field(min_length=6, max_length=12)


class UserProfile(BaseModel):
    user_id: str
    email: str
    tenant_id: str | None = None
    role: str | None = None
    is_internal_admin: bool = False


class SessionResponse(BaseModel):
    access_token: str
    expires_at: str
    refresh_token: str
    refresh_expires_at: str
    user: dict[str, Any]


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    refresh_token: str | None = None


class SwitchTenantRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    tenant_id: uuid.UUID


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


class CreateTenantRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    tenant_name: str = Field(min_length=1, max_length=200)


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=1024)


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    status: str = "ok"
    message: str


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    token: str = Field(min_length=16, max_length=512)
    new_password: str = Field(min_length=10, max_length=1024)


class ResetPasswordResponse(BaseModel):
    status: str = "ok"
    message: str


__all__ = [
    "ChangePasswordRequest",
    "CreateTenantRequest",
    "ForgotPasswordRequest",
    "ForgotPasswordResponse",
    "LoginRequest",
    "MeResponse",
    "RefreshRequest",
    "ResetPasswordRequest",
    "ResetPasswordResponse",
    "SessionResponse",
    "SignupOtpResponse",
    "SignupRequest",
    "SwitchTenantRequest",
    "TenantResponse",
    "UserProfile",
    "VerifySignupOtpRequest",
]
