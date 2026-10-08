"""Database Repository for Tenant Workspace, Domain Allowlist, and API Keys.

Architectural Standards:
------------------------
1. Pure Data Access:
   - Contains ONLY database queries (SQLAlchemy selects, inserts, updates, deletes).
   - No HTTP concepts, JSON serialization, or FastAPI dependencies live here.
2. Security & Tenant Scoping:
   - All queries filter explicitly by `tenant_id` as defense-in-depth on top of Postgres RLS.
   - All statements use bound parameters (`stmt = select(...)`) to eliminate SQL injection risks.
3. Clean & Readable:
   - Each method has a clear purpose, documented parameters, and return types.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, Sequence

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.tenants.models import ApiKey, Tenant, TenantDomain
from app.models.audit import AuditLog
from app.models.knowledge import KnowledgeChunk


class TenantRepository:
    """Encapsulates all database operations for tenants, domains, and API keys."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -------------------------------------------------------------------------
    # Tenant Workspace Queries & Updates
    # -------------------------------------------------------------------------

    async def get_tenant_by_id(self, tenant_id: uuid.UUID) -> Tenant | None:
        """Find a tenant by primary key UUID."""
        stmt = select(Tenant).where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_tenant_by_slug(self, slug: str) -> Tenant | None:
        """Find a tenant by its unique URL slug."""
        stmt = select(Tenant).where(Tenant.slug == slug.strip().lower(), Tenant.deleted_at.is_(None))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_tenant_settings(
        self,
        tenant: Tenant,
        name: str | None = None,
        timezone: str | None = None,
        updated_settings: dict[str, Any] | None = None,
    ) -> Tenant:
        """Update tenant configuration in place and mark modified."""
        if name is not None:
            tenant.name = name.strip()
        if timezone is not None:
            tenant.timezone = timezone.strip()
        if updated_settings is not None:
            merged = dict(tenant.settings or {})
            merged.update(updated_settings)
            tenant.settings = merged

        await self.session.flush()
        return tenant

    # -------------------------------------------------------------------------
    # Allowed Domains / Origins Queries & Mutations
    # -------------------------------------------------------------------------

    async def list_domains(self, tenant_id: uuid.UUID) -> Sequence[TenantDomain]:
        """Fetch all registered web origins for this tenant ordered by URL."""
        stmt = (
            select(TenantDomain)
            .where(TenantDomain.tenant_id == tenant_id)
            .order_by(TenantDomain.origin)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_domain(self, tenant_id: uuid.UUID, domain_id: uuid.UUID) -> TenantDomain | None:
        """Find a specific domain entry belonging to this tenant."""
        stmt = select(TenantDomain).where(
            TenantDomain.id == domain_id,
            TenantDomain.tenant_id == tenant_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_domain_by_origin(self, tenant_id: uuid.UUID, origin: str) -> TenantDomain | None:
        """Find if an origin is already registered for this tenant."""
        stmt = select(TenantDomain).where(
            TenantDomain.tenant_id == tenant_id,
            TenantDomain.origin == origin.strip().rstrip("/"),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def add_domain(
        self,
        tenant_id: uuid.UUID,
        origin: str,
        is_widget_origin: bool = True,
        is_admin_origin: bool = False,
        allow_wildcard: bool = False,
    ) -> TenantDomain:
        """Insert a newly allowed domain origin."""
        domain = TenantDomain(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            origin=origin.strip().rstrip("/"),
            is_widget_origin=is_widget_origin,
            is_admin_origin=is_admin_origin,
            allow_wildcard=allow_wildcard,
        )
        self.session.add(domain)
        await self.session.flush()
        return domain

    async def delete_domain(self, tenant_id: uuid.UUID, domain_id: uuid.UUID) -> bool:
        """Remove a domain from the allowlist. Returns True if deleted, False if not found."""
        domain = await self.get_domain(tenant_id, domain_id)
        if domain is None:
            return False
        await self.session.delete(domain)
        await self.session.flush()
        return True

    # -------------------------------------------------------------------------
    # API Key Queries & Mutations
    # -------------------------------------------------------------------------

    async def list_api_keys(self, tenant_id: uuid.UUID) -> Sequence[ApiKey]:
        """Fetch all issued API keys for this tenant, newest first."""
        stmt = (
            select(ApiKey)
            .where(ApiKey.tenant_id == tenant_id)
            .order_by(ApiKey.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_api_key(self, tenant_id: uuid.UUID, key_id: uuid.UUID) -> ApiKey | None:
        """Fetch an API key by ID belonging to this tenant."""
        stmt = select(ApiKey).where(
            ApiKey.id == key_id,
            ApiKey.tenant_id == tenant_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def save_api_key(self, api_key: ApiKey) -> ApiKey:
        """Persist a new ApiKey record."""
        self.session.add(api_key)
        await self.session.flush()
        return api_key

    async def revoke_api_key(self, api_key: ApiKey) -> None:
        """Revoke an active API key immediately."""
        api_key.revoked_at = datetime.now(UTC)
        api_key.is_active = False
        await self.session.flush()

    async def count_indexed_chunks(self, tenant_id: uuid.UUID) -> int:
        """Count chunks ready in the vector index for answering questions."""
        stmt = (
            select(func.count(KnowledgeChunk.id))
            .where(
                KnowledgeChunk.tenant_id == tenant_id,
                KnowledgeChunk.embedding_state == "indexed",
            )
        )
        result = await self.session.execute(stmt)
        return int(result.scalar_one() or 0)

    async def count_active_widget_keys(self, tenant_id: uuid.UUID) -> int:
        """Count active, non-revoked public widget keys."""
        stmt = (
            select(func.count(ApiKey.id))
            .where(
                ApiKey.tenant_id == tenant_id,
                ApiKey.key_type == "widget_public",
                ApiKey.revoked_at.is_(None),
            )
        )
        result = await self.session.execute(stmt)
        return int(result.scalar_one() or 0)

    # -------------------------------------------------------------------------
    # Audit Logging
    # -------------------------------------------------------------------------

    async def record_audit_log(
        self,
        tenant_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        action: str,
        target_type: str,
        target_id: str,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
    ) -> AuditLog:
        """Record an administrative audit log event."""
        log = AuditLog(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            before=before or {},
            after=after or {},
        )
        self.session.add(log)
        await self.session.flush()
        return log
