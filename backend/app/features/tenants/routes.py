"""HTTP Routes for Tenants, Domains, and API Keys.

All routes are mounted under `/v1/admin` and require valid authenticated tenant context
provided by `admin_session` and `claims_dep`.
"""

from __future__ import annotations

import uuid
from typing import Sequence

from fastapi import APIRouter, Request, Response, status

from app.api.deps import admin_session_dep, claims_dep, settings_dep
from app.features.tenants.schemas import (
    AgentConfigResponse,
    AgentSettingsRequest,
    ApiKeyCreateRequest,
    ApiKeyResponse,
    CreatedKeyResponse,
    DomainCreateRequest,
    DomainResponse,
    OnboardingActivateRequest,
    OnboardingActivateResponse,
    TenantDetailResponse,
    TenantUpdateRequest,
)
from app.features.tenants.service import TenantService

router = APIRouter(prefix="/v1/admin", tags=["tenants"])


# -----------------------------------------------------------------------------
# Tenant Profile & Settings Endpoints
# -----------------------------------------------------------------------------

@router.get("/tenant/me", response_model=TenantDetailResponse)
async def get_my_tenant(
    session: admin_session_dep,
    claims: claims_dep,
) -> TenantDetailResponse:
    """Retrieve active workspace profile and configuration."""
    service = TenantService(session)
    tenant = await service.get_tenant(claims.tenant_id)
    return TenantDetailResponse.model_validate(tenant)


@router.patch("/tenant/me", response_model=TenantDetailResponse)
async def patch_my_tenant(
    payload: TenantUpdateRequest,
    session: admin_session_dep,
    claims: claims_dep,
) -> TenantDetailResponse:
    """Update active workspace branding, greeting, tone, or business name."""
    service = TenantService(session)
    updated = await service.update_settings(claims.tenant_id, payload)
    await session.commit()
    return TenantDetailResponse.model_validate(updated)


# -----------------------------------------------------------------------------
# Conversational Agent Configuration Endpoints
# -----------------------------------------------------------------------------

@router.get("/agent", response_model=AgentConfigResponse)
async def get_agent(
    session: admin_session_dep,
    claims: claims_dep,
) -> AgentConfigResponse:
    """The caller's agent configuration, readiness checklist, and missing requirements."""
    service = TenantService(session)
    return await service.get_agent_config(claims.tenant_id)


@router.put("/agent")
async def update_agent(
    payload: AgentSettingsRequest,
    session: admin_session_dep,
    claims: claims_dep,
) -> dict:
    """Create or update the tenant's agent configuration and trigger audit trail."""
    service = TenantService(session)
    result = await service.update_agent_settings(
        tenant_id=claims.tenant_id,
        actor_user_id=claims.user_id,
        payload=payload,
    )
    await session.commit()
    return result


@router.post("/onboarding/activate", response_model=OnboardingActivateResponse)
async def activate_workspace(
    payload: OnboardingActivateRequest,
    request: Request,
    session: admin_session_dep,
    claims: claims_dep,
    settings: settings_dep,
) -> OnboardingActivateResponse:
    """Activate new tenant workspace during initial onboarding."""
    service = TenantService(session)
    result = await service.activate_onboarding(
        tenant_id=claims.tenant_id,
        payload=payload,
        settings=settings,
        request=request,
    )
    await session.commit()
    return result


# -----------------------------------------------------------------------------
# Domain & Origin Allowlist Endpoints
# -----------------------------------------------------------------------------

@router.get("/domains", response_model=list[DomainResponse])
async def list_tenant_domains(
    session: admin_session_dep,
    claims: claims_dep,
) -> list[DomainResponse]:
    """List all registered web origins permitted to embed the chat widget."""
    service = TenantService(session)
    domains = await service.list_domains(claims.tenant_id)
    return [DomainResponse.model_validate(d) for d in domains]


@router.post("/domains", response_model=DomainResponse, status_code=status.HTTP_201_CREATED)
async def add_tenant_domain(
    payload: DomainCreateRequest,
    session: admin_session_dep,
    claims: claims_dep,
) -> DomainResponse:
    """Register a new authorized web origin for the widget."""
    service = TenantService(session)
    domain = await service.add_domain(claims.tenant_id, payload)
    await session.commit()
    return DomainResponse.model_validate(domain)


@router.delete("/domains/{domain_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tenant_domain(
    domain_id: uuid.UUID,
    session: admin_session_dep,
    claims: claims_dep,
) -> Response:
    """Remove a web origin from the allowlist."""
    service = TenantService(session)
    await service.remove_domain(claims.tenant_id, domain_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# -----------------------------------------------------------------------------
# API Keys Endpoints
# -----------------------------------------------------------------------------

@router.get("/api-keys", response_model=list[ApiKeyResponse])
async def list_api_keys(
    session: admin_session_dep,
    claims: claims_dep,
) -> list[ApiKeyResponse]:
    """List all issued API keys for the current tenant (secrets are masked)."""
    service = TenantService(session)
    return await service.list_api_keys(claims.tenant_id)


@router.post("/api-keys", response_model=CreatedKeyResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    payload: ApiKeyCreateRequest,
    session: admin_session_dep,
    claims: claims_dep,
    settings: settings_dep,
) -> CreatedKeyResponse:
    """Issue a new API key. The full secret is returned ONCE and never stored."""
    service = TenantService(session)
    return await service.issue_api_key(
        tenant_id=claims.tenant_id,
        actor_user_id=claims.user_id,
        payload=payload,
        pepper=settings.api_key_hash_pepper,
        is_production=settings.is_production,
    )


@router.post("/api-keys/{key_id}/revoke", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_api_key(
    key_id: uuid.UUID,
    session: admin_session_dep,
    claims: claims_dep,
) -> Response:
    """Revoke an active API key immediately."""
    service = TenantService(session)
    await service.revoke_api_key(claims.tenant_id, claims.user_id, key_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
