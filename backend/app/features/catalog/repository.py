"""Database access repository for catalog items, tags, and ingestion jobs.

All database queries for the catalog domain are strictly encapsulated in this class.
Every query is parameter-bound, scoped to the tenant, and written in clear, step-by-step
SQLAlchemy statements so any developer can easily read, audit, and maintain it.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import CatalogItem, CatalogItemTag, Tag
from app.models.ingestion import IngestionJob, IngestionRow


class CatalogRepository:
    """Manages all database operations for catalog items, tags, and import jobs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -------------------------------------------------------------------------
    # Catalog Item Queries
    # -------------------------------------------------------------------------

    async def list_items(
        self,
        tenant_id: uuid.UUID,
        entity_type: str | None = None,
        status: str | None = None,
        is_published: bool | None = None,
        search_query: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[CatalogItem]:
        """Fetch a paginated list of catalog items belonging to a tenant.
        
        Applies optional filters for entity type, active status, published state,
        and case-insensitive name search.
        """
        stmt = select(CatalogItem).where(CatalogItem.tenant_id == tenant_id)

        # Filter by entity type (e.g. 'room', 'tour', 'product') if provided
        if entity_type:
            stmt = stmt.where(CatalogItem.entity_type == entity_type)

        # Filter by publication status if provided
        if status:
            stmt = stmt.where(CatalogItem.status == status)

        # Filter by published flag if provided
        if is_published is not None:
            stmt = stmt.where(CatalogItem.is_published == is_published)

        # Search by item name if search query provided
        if search_query:
            clean_search = f"%{search_query.strip()}%"
            stmt = stmt.where(CatalogItem.name.ilike(clean_search))

        # Order by newest items first
        stmt = stmt.order_by(CatalogItem.created_at.desc())
        stmt = stmt.limit(limit).offset(offset)

        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_item(
        self, tenant_id: uuid.UUID, item_id: uuid.UUID
    ) -> CatalogItem | None:
        """Fetch a single catalog item by ID, scoped to the tenant."""
        stmt = select(CatalogItem).where(
            CatalogItem.tenant_id == tenant_id,
            CatalogItem.id == item_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_item_by_slug(
        self, tenant_id: uuid.UUID, slug: str
    ) -> CatalogItem | None:
        """Fetch a single catalog item by its URL slug, scoped to the tenant."""
        stmt = select(CatalogItem).where(
            CatalogItem.tenant_id == tenant_id,
            CatalogItem.slug == slug,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def is_slug_taken(
        self, tenant_id: uuid.UUID, slug: str, exclude_id: uuid.UUID | None = None
    ) -> bool:
        """Check if a slug is already used by another item in this tenant."""
        stmt = select(CatalogItem.id).where(
            CatalogItem.tenant_id == tenant_id,
            CatalogItem.slug == slug,
        )
        if exclude_id is not None:
            stmt = stmt.where(CatalogItem.id != exclude_id)

        result = await self.session.execute(stmt)
        return result.first() is not None

    async def count_items(
        self, tenant_id: uuid.UUID, status: str | None = None
    ) -> int:
        """Count the total number of catalog items for a tenant."""
        stmt = select(func.count(CatalogItem.id)).where(CatalogItem.tenant_id == tenant_id)
        if status:
            stmt = stmt.where(CatalogItem.status == status)

        result = await self.session.execute(stmt)
        return result.scalar_one() or 0

    # -------------------------------------------------------------------------
    # Catalog Item Mutations
    # -------------------------------------------------------------------------

    async def create_item(
        self,
        tenant_id: uuid.UUID,
        entity_type: str,
        name: str,
        slug: str,
        headline: str | None = None,
        description: str | None = None,
        attributes: dict[str, Any] | None = None,
        price_state: str = "unknown",
        price_min: Decimal | None = None,
        price_max: Decimal | None = None,
        currency: str | None = None,
        availability_state: str = "unknown",
        contact: dict[str, Any] | None = None,
        location: dict[str, Any] | None = None,
        media: list[dict[str, Any]] | None = None,
        search_text: str | None = None,
        status: str = "active",
        is_published: bool = True,
        external_ref: str | None = None,
    ) -> CatalogItem:
        """Insert a new catalog item into the database."""
        item = CatalogItem(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            entity_type=entity_type,
            name=name,
            slug=slug,
            headline=headline,
            description=description,
            attributes=attributes or {},
            price_state=price_state,
            price_min=price_min,
            price_max=price_max,
            currency=currency,
            availability_state=availability_state,
            contact=contact or {},
            location=location or {},
            media=media or [],
            search_text=search_text,
            status=status,
            is_published=is_published,
            external_ref=external_ref,
            embedding_state="pending",
        )
        self.session.add(item)
        await self.session.flush()
        return item

    async def delete_item(self, item: CatalogItem) -> None:
        """Remove a catalog item and all associated tag links."""
        await self.session.delete(item)
        await self.session.flush()

    # -------------------------------------------------------------------------
    # Tag Queries & Association Management
    # -------------------------------------------------------------------------

    async def list_tags(
        self, tenant_id: uuid.UUID, entity_type: str | None = None
    ) -> Sequence[Tag]:
        """Retrieve all tags created for a tenant."""
        stmt = select(Tag).where(Tag.tenant_id == tenant_id)
        if entity_type:
            stmt = stmt.where(
                (Tag.entity_type == entity_type) | (Tag.entity_type.is_(None))
            )
        stmt = stmt.order_by(Tag.name.asc())
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_or_create_tag(
        self, tenant_id: uuid.UUID, name: str, slug: str, entity_type: str | None = None
    ) -> Tag:
        """Find an existing tag by slug or create it if missing."""
        stmt = select(Tag).where(Tag.tenant_id == tenant_id, Tag.slug == slug)
        result = await self.session.execute(stmt)
        tag = result.scalar_one_or_none()

        if tag is None:
            tag = Tag(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                name=name,
                slug=slug,
                entity_type=entity_type,
                synonyms=[],
            )
            self.session.add(tag)
            await self.session.flush()

        return tag

    async def get_item_tag_names(
        self, tenant_id: uuid.UUID, item_id: uuid.UUID
    ) -> list[str]:
        """Fetch all tag names linked to a single catalog item."""
        stmt = (
            select(Tag.name)
            .join(CatalogItemTag, CatalogItemTag.tag_id == Tag.id)
            .where(
                CatalogItemTag.tenant_id == tenant_id,
                CatalogItemTag.item_id == item_id,
            )
            .order_by(Tag.name.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_batch_item_tag_names(
        self, tenant_id: uuid.UUID, item_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, list[str]]:
        """Fetch tag names for multiple catalog items in a single query (prevents N+1 query problem)."""
        if not item_ids:
            return {}

        stmt = (
            select(CatalogItemTag.item_id, Tag.name)
            .join(Tag, Tag.id == CatalogItemTag.tag_id)
            .where(
                CatalogItemTag.tenant_id == tenant_id,
                CatalogItemTag.item_id.in_(item_ids),
            )
            .order_by(Tag.name.asc())
        )
        result = await self.session.execute(stmt)

        tag_map: dict[uuid.UUID, list[str]] = defaultdict(list)
        for item_id, tag_name in result.all():
            tag_map[item_id].append(tag_name)

        return dict(tag_map)

    async def sync_item_tags(
        self, tenant_id: uuid.UUID, item_id: uuid.UUID, tag_names: list[str]
    ) -> None:
        """Synchronize the tags attached to a catalog item.
        
        Steps:
            1. Clear existing CatalogItemTag links for this item.
            2. For each tag name provided, resolve or create the Tag.
            3. Insert fresh CatalogItemTag junction rows.
        """
        # Step 1: Remove existing associations
        existing_stmt = select(CatalogItemTag).where(
            CatalogItemTag.tenant_id == tenant_id,
            CatalogItemTag.item_id == item_id,
        )
        existing_links = (await self.session.execute(existing_stmt)).scalars().all()
        for link in existing_links:
            await self.session.delete(link)

        # Step 2: Ensure tags exist and re-link them
        for raw_name in tag_names:
            clean_name = raw_name.strip()
            if not clean_name:
                continue

            slug = "".join(c if c.isalnum() else "-" for c in clean_name.lower()).strip("-")
            slug = slug[:120] or "tag"
            tag = await self.get_or_create_tag(tenant_id, clean_name, slug)

            link = CatalogItemTag(
                tenant_id=tenant_id,
                item_id=item_id,
                tag_id=tag.id,
            )
            self.session.add(link)

        await self.session.flush()

    # -------------------------------------------------------------------------
    # Ingestion / Import Jobs
    # -------------------------------------------------------------------------

    async def get_ingestion_job(
        self, tenant_id: uuid.UUID, job_id: uuid.UUID
    ) -> IngestionJob | None:
        """Fetch an ingestion job by ID, scoped to the tenant."""
        stmt = select(IngestionJob).where(
            IngestionJob.tenant_id == tenant_id,
            IngestionJob.id == job_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_ingestion_job(
        self,
        tenant_id: uuid.UUID,
        source_type: str,
        source_ref: str | None = None,
        total_rows: int = 0,
        column_mapping: dict[str, Any] | None = None,
        created_by: uuid.UUID | None = None,
    ) -> IngestionJob:
        """Create a new import tracking job."""
        job = IngestionJob(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            source_type=source_type,
            source_ref=source_ref,
            status="queued",
            total_rows=total_rows,
            processed_rows=0,
            created_rows=0,
            updated_rows=0,
            rejected_rows=0,
            column_mapping=column_mapping or {},
            tag_suggestions={},
            stats={},
            created_by=created_by,
        )
        self.session.add(job)
        await self.session.flush()
        return job

    async def list_ingestion_jobs(
        self, tenant_id: uuid.UUID, limit: int = 20
    ) -> Sequence[IngestionJob]:
        """List recent spreadsheet import jobs for a tenant."""
        stmt = (
            select(IngestionJob)
            .where(IngestionJob.tenant_id == tenant_id)
            .order_by(IngestionJob.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
