"""Unit and integration tests for the features/tenants module."""

import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.tenants.models import ApiKey, Tenant
from app.features.tenants.repository import TenantRepository
from app.features.tenants.schemas import (
    AgentAction,
    AgentConfigResponse,
    AgentSettingsRequest,
)
from app.features.tenants.service import TenantService


def test_agent_schemas():
    """Verify validation and serialization on agent schemas."""
    action = AgentAction(
        id="act-1",
        label="Call Us",
        kind="phone",
        value="+1234567890",
    )
    assert action.kind == "phone"

    req = AgentSettingsRequest(
        business_name="Acme Hotel",
        greeting="Welcome to Acme!",
        brand_color="#2563EB",
        chips=["Book Room", "Directions"],
        actions=[action],
    )
    assert req.business_name == "Acme Hotel"
    assert len(req.chips) == 2


@pytest.mark.asyncio
async def test_tenant_repository_counters(db_session: AsyncSession, make_tenant):
    """Test repository counter queries for agent readiness."""
    tenant = await make_tenant(name="Counter Tenant", slug="counter-tenant")
    repo = TenantRepository(db_session)

    # Initially zero chunks and keys
    chunks = await repo.count_indexed_chunks(tenant.id)
    assert chunks == 0

    keys = await repo.count_active_widget_keys(tenant.id)
    assert keys == 0

    # Add a public widget key
    key = ApiKey(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        key_type="widget_public",
        key_prefix="pk_live_12345",
        secret_hash="hashxyz",
        label="Test Key",
    )
    db_session.add(key)
    await db_session.flush()

    keys_after = await repo.count_active_widget_keys(tenant.id)
    assert keys_after == 1


@pytest.mark.asyncio
async def test_tenant_agent_config_and_update(db_session: AsyncSession, make_tenant):
    """Test TenantService agent configuration retrieval and update orchestration."""
    from app.features.auth.models import User

    tenant = await make_tenant(name="Agent Config Tenant", slug="agent-config-tenant")
    user = User(
        id=uuid.uuid4(),
        email="testadmin@example.com",
        password_hash="pw_hash_test",
        display_name="Admin Test",
    )
    db_session.add(user)
    await db_session.flush()

    service = TenantService(db_session)

    # 1. Fetch initial agent config (should have missing items since no actions, keys, or chunks)
    config = await service.get_agent_config(tenant.id)
    assert isinstance(config, AgentConfigResponse)
    assert config.tenant_name == "Agent Config Tenant"
    assert config.ready is False
    assert len(config.missing) > 0

    # 2. Update agent configuration
    update_req = AgentSettingsRequest(
        business_name="Refined Tenant",
        greeting="Hi there! How can we assist you?",
        brand_color="#0055FF",
        chips=["Check In", "Amenities"],
        actions=[{"id": "act-wa", "label": "WhatsApp", "kind": "link", "value": "https://wa.me/123"}],
    )
    result = await service.update_agent_settings(tenant.id, user.id, update_req)

    settings = result["settings"]
    assert settings["business_name"] == "Refined Tenant"
    assert settings["greeting"] == "Hi there! How can we assist you?"
    assert settings["branding"]["primary_color"] == "#0055FF"
    assert len(settings["chips"]) == 2
