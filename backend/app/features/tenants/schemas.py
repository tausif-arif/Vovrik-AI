"""Pydantic validation schemas for tenants, domains, and API keys.

Guarantees:
-----------
- All inputs are strongly typed and sanitized with length limits to prevent DoS payloads.
- Secret keys are ONLY exposed once in `CreatedKeyResponse`; standard list/get endpoints
  return `ApiKeyResponse` which only exposes prefix and status.
- Origin URLs are validated to ensure valid schemes (http/https).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


# -----------------------------------------------------------------------------
# Tenant Schemas
# -----------------------------------------------------------------------------

class TenantDetailResponse(BaseModel):
    """Detailed profile of the active tenant workspace."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    status: str
    timezone: str
    default_locale: str
    supported_locales: list[str]
    vertical_pack_slug: str
    settings: dict[str, Any]
    kill_switch: bool
    chat_retention_days: int
    created_at: datetime


class TenantUpdateRequest(BaseModel):
    """Payload to update tenant metadata, branding, or AI behavior settings."""
    model_config = ConfigDict(extra="ignore")

    name: str | None = Field(default=None, min_length=1, max_length=255)
    timezone: str | None = Field(default=None, max_length=64)
    business_name: str | None = Field(default=None, max_length=255)
    business_type: str | None = Field(default=None, max_length=100)
    greeting: str | None = Field(default=None, max_length=500)
    tone: str | None = Field(default=None, max_length=100)
    brand_color: str | None = Field(default=None, max_length=7)
    custom_instructions: str | None = Field(default=None, max_length=2000)

    @field_validator("brand_color")
    @classmethod
    def validate_hex_color(cls, v: str | None) -> str | None:
        if v is not None:
            clean = v.strip().lower()
            if not clean.startswith("#") or len(clean) != 7:
                raise ValueError("brand_color must be a 7-character hex code like #2563EB")
            return clean
        return v


class OnboardingActivateRequest(BaseModel):
    """Onboarding completion payload for initial tenant workspace activation."""
    model_config = ConfigDict(extra="ignore")

    business_name: str = Field(min_length=1, max_length=255)
    business_type: str = Field(default="general", max_length=100)
    website_url: str | None = Field(default=None, max_length=500)
    greeting: str | None = Field(default=None, max_length=500)
    brand_color: str | None = Field(default=None, max_length=7)


# -----------------------------------------------------------------------------
# Domain & Origin Allowlist Schemas
# -----------------------------------------------------------------------------

class DomainCreateRequest(BaseModel):
    """Register an authorized origin for embedding the public chat widget."""
    model_config = ConfigDict(extra="ignore")

    origin: str = Field(min_length=4, max_length=500, description="Web origin like 'https://example.com'")
    is_widget_origin: bool = Field(default=True, description="Allow widget embeds from this origin")
    is_admin_origin: bool = Field(default=False, description="Allow dashboard logins from this origin")
    allow_wildcard: bool = Field(default=False, description="Allow subdomains (e.g. *.example.com)")

    @field_validator("origin")
    @classmethod
    def clean_origin(cls, v: str) -> str:
        cleaned = v.strip().rstrip("/")
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            raise ValueError("origin must begin with http:// or https://")
        return cleaned


class DomainResponse(BaseModel):
    """Registered origin representation."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    origin: str
    is_widget_origin: bool
    is_admin_origin: bool
    allow_wildcard: bool
    created_at: datetime


# -----------------------------------------------------------------------------
# API Key Schemas
# -----------------------------------------------------------------------------

class ApiKeyCreateRequest(BaseModel):
    """Parameters to issue a new API key."""
    model_config = ConfigDict(extra="ignore")

    key_type: Literal["widget_public", "server"] = Field(
        default="widget_public",
        description="'widget_public' for website chat embed; 'server' for backend integrations."
    )
    label: str = Field(default="", max_length=255, description="Human readable name (e.g. 'Production Website')")


class ApiKeyResponse(BaseModel):
    """Safe view of an API key (never exposes the secret hash)."""
    id: str
    label: str | None
    prefix: str
    key_type: str
    scopes: list[str]
    usable: bool
    is_active: bool
    expires_at: str | None
    last_used_at: str | None
    created_at: str
    allowed_origins: list[str]


class CreatedKeyResponse(BaseModel):
    """Returned exactly once upon creation. Contains the full secret key string."""
    id: str
    label: str
    key_type: str
    prefix: str
    key: str
    allowed_origins: list[str]


__all__ = [
    "ApiKeyCreateRequest",
    "ApiKeyResponse",
    "CreatedKeyResponse",
    "DomainCreateRequest",
    "DomainResponse",
    "OnboardingActivateRequest",
    "TenantDetailResponse",
    "TenantUpdateRequest",
]
