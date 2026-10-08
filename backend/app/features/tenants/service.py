"""Business Logic & Service Layer for Tenants, Domains, and API Keys.

Architectural Standards & Security Rules:
------------------------------------------
1. Pure Business Orchestration:
   - Coordinates tenant settings, origin verification, and API key lifecycles.
   - All database statements are delegated to `TenantRepository`.
2. Security Guarantees:
   - API Key Secrets: Generated with 32 bytes of cryptographic entropy (`secrets.token_urlsafe`).
     Only the prefix is stored in plaintext; the secret is hashed using HMAC-SHA256 with a
     server-side pepper. The full key is returned ONCE to the user upon creation.
   - Origin Scoping: API keys are validated in tandem with registered origins in `TenantDomain`.
   - Audit Logging: Every key issuance and revocation is logged to `AuditLog` with actor user ID.
3. Code Clarity:
   - Step-by-step readable code without obscure one-liners.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.rls import set_tenant
from app.errors import Conflict, NotFound, ValidationFailed
from app.features.tenants.models import ApiKey, Tenant, TenantDomain
from app.features.tenants.repository import TenantRepository
from app.features.tenants.schemas import (
    ApiKeyCreateRequest,
    ApiKeyResponse,
    CreatedKeyResponse,
    DomainCreateRequest,
    OnboardingActivateRequest,
    TenantUpdateRequest,
)
from app.services import api_keys as api_keys_service
from app.services.tenants import (
    ResolvedWidgetTenant,
    host_matches,
    normalise_origin,
    origin_allowed,
    resolve_widget_tenant,
)


class TenantService:
    """Coordinates tenant workspace profiles, allowed origins, and API keys."""

    def __init__(self, session: AsyncSession, repo: TenantRepository | None = None) -> None:
        self.session = session
        self.repo = repo or TenantRepository(session)

    # -------------------------------------------------------------------------
    # Tenant Profile & Settings
    # -------------------------------------------------------------------------

    async def get_tenant(self, tenant_id: uuid.UUID) -> Tenant:
        """Fetch tenant profile by ID or raise NotFound."""
        tenant = await self.repo.get_tenant_by_id(tenant_id)
        if tenant is None:
            raise NotFound("tenant workspace not found")
        return tenant

    async def update_settings(
        self, tenant_id: uuid.UUID, payload: TenantUpdateRequest
    ) -> Tenant:
        """Update tenant branding, greeting, tone, or business name."""
        tenant = await self.get_tenant(tenant_id)

        # Collect JSONB settings updates
        settings_update: dict[str, Any] = {}
        if payload.business_name is not None:
            settings_update["business_name"] = payload.business_name.strip()
        if payload.business_type is not None:
            settings_update["business_type"] = payload.business_type.strip()
        if payload.greeting is not None:
            settings_update["greeting"] = payload.greeting.strip()
        if payload.tone is not None:
            settings_update["tone"] = payload.tone.strip()
        if payload.brand_color is not None:
            settings_update["brand_color"] = payload.brand_color
        if payload.custom_instructions is not None:
            settings_update["custom_instructions"] = payload.custom_instructions.strip()

        return await self.repo.update_tenant_settings(
            tenant=tenant,
            name=payload.name,
            timezone=payload.timezone,
            updated_settings=settings_update if settings_update else None,
        )

    async def activate_onboarding(
        self, tenant_id: uuid.UUID, payload: OnboardingActivateRequest
    ) -> Tenant:
        """Complete the onboarding wizard for a new business workspace."""
        tenant = await self.get_tenant(tenant_id)

        settings_update: dict[str, Any] = {
            "business_name": payload.business_name.strip(),
            "business_type": payload.business_type.strip(),
        }
        if payload.greeting:
            settings_update["greeting"] = payload.greeting.strip()
        if payload.brand_color:
            settings_update["brand_color"] = payload.brand_color

        # If website URL is supplied, register it as an allowed origin
        if payload.website_url:
            clean_origin = payload.website_url.strip().rstrip("/")
            if clean_origin.startswith("http://") or clean_origin.startswith("https://"):
                existing = await self.repo.get_domain_by_origin(tenant_id, clean_origin)
                if not existing:
                    await self.repo.add_domain(
                        tenant_id=tenant_id,
                        origin=clean_origin,
                        is_widget_origin=True,
                    )

        tenant.status = "active"
        return await self.repo.update_tenant_settings(
            tenant=tenant,
            name=payload.business_name.strip(),
            updated_settings=settings_update,
        )

    # -------------------------------------------------------------------------
    # Allowed Domains / Origins
    # -------------------------------------------------------------------------

    async def list_domains(self, tenant_id: uuid.UUID) -> list[TenantDomain]:
        """List all registered origins for the tenant."""
        domains = await self.repo.list_domains(tenant_id)
        return list(domains)

    async def add_domain(
        self, tenant_id: uuid.UUID, payload: DomainCreateRequest
    ) -> TenantDomain:
        """Register a new web origin for embedding the widget."""
        existing = await self.repo.get_domain_by_origin(tenant_id, payload.origin)
        if existing is not None:
            raise Conflict(f"origin '{payload.origin}' is already registered")

        return await self.repo.add_domain(
            tenant_id=tenant_id,
            origin=payload.origin,
            is_widget_origin=payload.is_widget_origin,
            is_admin_origin=payload.is_admin_origin,
            allow_wildcard=payload.allow_wildcard,
        )

    async def remove_domain(self, tenant_id: uuid.UUID, domain_id: uuid.UUID) -> None:
        """Delete an origin from the allowlist."""
        deleted = await self.repo.delete_domain(tenant_id, domain_id)
        if not deleted:
            raise NotFound("domain origin not found")

    # -------------------------------------------------------------------------
    # API Keys Management
    # -------------------------------------------------------------------------

    async def list_api_keys(self, tenant_id: uuid.UUID) -> list[ApiKeyResponse]:
        """Fetch all issued API keys formatted safely without exposing secret digests."""
        keys = await self.repo.list_api_keys(tenant_id)
        domains = await self.repo.list_domains(tenant_id)
        allowed_origins = [d.origin for d in domains]

        now = datetime.now(UTC)
        result: list[ApiKeyResponse] = []
        for key in keys:
            usable = bool(
                key.is_active
                and key.revoked_at is None
                and (key.expires_at is None or key.expires_at > now)
            )
            result.append(
                ApiKeyResponse(
                    id=str(key.id),
                    label=key.label,
                    prefix=key.key_prefix,
                    key_type=key.key_type,
                    scopes=list(key.scopes),
                    usable=usable,
                    is_active=key.is_active,
                    expires_at=key.expires_at.isoformat() if key.expires_at else None,
                    last_used_at=key.last_used_at.isoformat() if key.last_used_at else None,
                    created_at=key.created_at.isoformat(),
                    allowed_origins=allowed_origins,
                )
            )
        return result

    async def issue_api_key(
        self,
        tenant_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        payload: ApiKeyCreateRequest,
        pepper: str,
        is_production: bool,
    ) -> CreatedKeyResponse:
        """Generate, persist, and audit a new API key.
        
        Security:
            Scopes are derived server-side based on key_type.
            'widget_public' gets only ['widget'].
            'server' gets ['server', 'admin'].
        """
        scopes = ["widget"] if payload.key_type == "widget_public" else ["server", "admin"]
        label = payload.label.strip() or f"{payload.key_type} key"

        # 1. Build cryptographic key pair and peppered hash
        key, issued = api_keys_service.build_api_key(
            tenant_id=tenant_id,
            key_type=payload.key_type,
            scopes=scopes,
            label=label,
            pepper=pepper,
            is_production=is_production,
        )

        # 2. Persist to database
        await self.repo.save_api_key(key)

        # 3. Record audit trail
        await self.repo.record_audit_log(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action="api_key.issued",
            target_type="api_key",
            target_id=str(key.id),
            after={
                "key_type": payload.key_type,
                "label": label,
                "prefix": key.key_prefix,
            },
        )
        await self.session.commit()

        # 4. Restore tenant context after commit
        await set_tenant(self.session, str(tenant_id))

        # 5. Fetch allowed origins for response
        domains = await self.repo.list_domains(tenant_id)
        origins = [d.origin for d in domains]

        # 6. Return response containing the full plaintext key once
        return CreatedKeyResponse(
            id=str(key.id),
            label=key.label or "",
            key_type=key.key_type,
            prefix=key.key_prefix,
            key=issued.full_key,
            allowed_origins=origins,
        )

    async def revoke_api_key(
        self, tenant_id: uuid.UUID, actor_user_id: uuid.UUID, key_id: uuid.UUID
    ) -> None:
        """Revoke an API key immediately and record the action in audit logs."""
        key = await self.repo.get_api_key(tenant_id, key_id)
        if key is None:
            raise NotFound("api key not found")

        if key.revoked_at is None:
            await self.repo.revoke_api_key(key)
            await self.repo.record_audit_log(
                tenant_id=tenant_id,
                actor_user_id=actor_user_id,
                action="api_key.revoked",
                target_type="api_key",
                target_id=str(key.id),
                after={"prefix": key.key_prefix, "status": "revoked"},
            )
            await self.session.commit()


__all__ = [
    "ResolvedWidgetTenant",
    "TenantService",
    "host_matches",
    "normalise_origin",
    "origin_allowed",
    "resolve_widget_tenant",
]
