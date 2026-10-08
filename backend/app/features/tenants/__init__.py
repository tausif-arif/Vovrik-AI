"""Tenants feature module: workspace configuration, domains, and API keys."""

from app.features.tenants.models import ApiKey, Tenant, TenantDomain
from app.features.tenants.repository import TenantRepository
from app.features.tenants.service import (
    ResolvedWidgetTenant,
    TenantService,
    host_matches,
    normalise_origin,
    origin_allowed,
    resolve_widget_tenant,
)

__all__ = [
    "ApiKey",
    "ResolvedWidgetTenant",
    "Tenant",
    "TenantDomain",
    "TenantRepository",
    "TenantService",
    "host_matches",
    "normalise_origin",
    "origin_allowed",
    "resolve_widget_tenant",
]
