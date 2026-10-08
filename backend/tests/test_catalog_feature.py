"""Unit and integration tests for the features/catalog module."""

import uuid
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.catalog.models import CatalogItem, Tag
from app.features.catalog.repository import CatalogRepository
from app.features.catalog.schemas import CatalogItemCreate, CatalogItemUpdate, TagCreate
from app.features.catalog.service import CatalogService, build_search_text, slugify_name


def test_slugify_and_search_text_helpers():
    """Verify string processing helpers for catalog items."""
    slug = slugify_name("Deluxe Ocean Suite #42!")
    assert slug == "deluxe-ocean-suite-42"

    search_text = build_search_text(
        name="Mountain Villa",
        headline="Scenic mountain retreat",
        description="Cozy fireplace with hot tub",
        tags=["luxury", "mountain"],
        attributes={"bedrooms": 3, "bathrooms": 2},
    )
    assert "Mountain Villa" in search_text
    assert "Scenic mountain retreat" in search_text
    assert "Tags: luxury, mountain" in search_text
    assert "bedrooms: 3" in search_text


@pytest.mark.asyncio
async def test_catalog_repository_crud(db_session: AsyncSession, make_tenant):
    """Test repository level catalog creation, queries, and tag association."""
    tenant = await make_tenant(name="Repo Test Tenant", slug="repo-test-tenant")
    repo = CatalogRepository(db_session)

    # 1. Create Catalog Item
    item = await repo.create_item(
        tenant_id=tenant.id,
        entity_type="stay",
        name="Sunset Chalet",
        slug="sunset-chalet",
        headline="Stunning sunset views",
        description="Private balcony over the cliff",
        status="active",
        is_published=True,
    )
    assert item.id is not None
    assert item.name == "Sunset Chalet"

    # 2. Check slug is taken
    is_taken = await repo.is_slug_taken(tenant.id, "sunset-chalet")
    assert is_taken is True

    is_free = await repo.is_slug_taken(tenant.id, "available-chalet")
    assert is_free is False

    # 3. Tag management and batch linking
    await repo.sync_item_tags(tenant.id, item.id, ["cliffside", "romantic"])
    tags = await repo.get_item_tag_names(tenant.id, item.id)
    assert sorted(tags) == ["cliffside", "romantic"]

    # 4. Batch query tags
    batch_map = await repo.get_batch_item_tag_names(tenant.id, [item.id])
    assert item.id in batch_map
    assert sorted(batch_map[item.id]) == ["cliffside", "romantic"]

    # 5. List items with filters
    items = await repo.list_items(tenant.id, entity_type="stay")
    assert len(items) == 1
    assert items[0].id == item.id


@pytest.mark.asyncio
async def test_catalog_service_workflows(db_session: AsyncSession, make_tenant):
    """Test high-level service workflows including search text synthesis and updates."""
    tenant = await make_tenant(name="Service Test Tenant", slug="service-test-tenant")
    service = CatalogService(db_session)

    # 1. Create Item via service
    create_payload = CatalogItemCreate(
        entity_type="experience",
        name="Scuba Diving Adventure",
        headline="Explore the coral reef",
        description="Certified PADI guide included",
        tags=["adventure", "water-sports"],
        price_min=120.0,
        price_max=150.0,
        currency="USD",
    )
    response = await service.create_item(tenant.id, create_payload)
    assert response.name == "Scuba Diving Adventure"
    assert response.slug.startswith("scuba-diving-adventure")
    assert sorted(response.tags) == ["adventure", "water-sports"]

    # 2. List items via service
    item_list = await service.list_items(tenant.id)
    assert len(item_list) == 1
    assert item_list[0].id == response.id
    assert sorted(item_list[0].tags) == ["adventure", "water-sports"]

    # 3. Update Item
    item_uuid = uuid.UUID(response.id)
    update_payload = CatalogItemUpdate(
        headline="Updated coral reef excursion",
        tags=["adventure", "ocean"],
    )
    updated = await service.update_item(tenant.id, item_uuid, update_payload)
    assert updated.headline == "Updated coral reef excursion"
    assert sorted(updated.tags) == ["adventure", "ocean"]

    # 4. Delete Item
    await service.delete_item(tenant.id, item_uuid)
    remaining = await service.list_items(tenant.id)
    assert len(remaining) == 0
