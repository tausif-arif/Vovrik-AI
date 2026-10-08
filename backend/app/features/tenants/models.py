"""SQLAlchemy database models for tenants, allowed domains, and API keys.

Domain Entities:
----------------
1. Tenant:
   - Root multi-tenant entity representing a client business or organization.
   - Holds vertical pack configuration, rate limits, token budgets, and customizable
     branding/bot settings (`settings` JSONB).
2. TenantDomain:
   - Origin allowlist (CORS and widget origin verification).
   - Only origins registered here can embed and initialize the public chat widget.
3. ApiKey:
   - Authentication tokens for public widget (`widget_public`) or server API integrations (`server`).
   - Prefix is stored in plaintext (`key_prefix`) for human recognition.
   - Secret is stored as an HMAC-SHA256 digest (`secret_hash`) with a server-side pepper.
4. RefreshToken:
   - Long-lived session rotation tokens tied to tenant memberships.
"""

from __future__ import annotations

from app.models.tenant import (
    ApiKey,
    RefreshToken,
    Tenant,
    TenantDomain,
)

__all__ = [
    "ApiKey",
    "RefreshToken",
    "Tenant",
    "TenantDomain",
]
