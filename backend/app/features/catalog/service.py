"""Business logic and workflow orchestration for the catalog domain.

This service coordinates:
1. Product/service catalog lifecycle (create, update, delete, search text indexing).
2. Item categorization and multilingual tag synchronization.
3. Spreadsheet import ingestion workflows (upload, mapping preview, and database confirmation).
"""

from __future__ import annotations

import re
import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound, ValidationFailed
from app.features.catalog.models import CatalogItem, Tag
from app.features.catalog.repository import CatalogRepository
from app.features.catalog.schemas import (
    CatalogItemCreate,
    CatalogItemResponse,
    CatalogItemUpdate,
    ColumnMapping,
    ImportConfirmResponse,
    ImportJobResponse,
    ImportPreviewResponse,
    ImportUploadResponse,
    MappedField,
    TagCreate,
    TagResponse,
)
from app.services.catalog_import import (
    MAX_IMPORT_ROWS,
    PREVIEW_ROWS,
    build_preview,
    commit_import,
    heuristic_mapping,
    parse_mapping_json,
    parse_upload,
)

# Regex to strip non-alphanumeric characters when generating URL slugs
SLUG_CLEAN_REGEX = re.compile(r"[^a-z0-9]+")
ALLOWED_UPLOAD_SUFFIXES = {".csv", ".tsv", ".txt", ".xlsx", ".xls"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


def slugify_name(name: str) -> str:
    """Convert an arbitrary item name into a clean, URL-safe slug."""
    cleaned = SLUG_CLEAN_REGEX.sub("-", name.strip().lower()).strip("-")
    return cleaned[:240] or "item"


def build_search_text(
    name: str,
    headline: str | None,
    description: str | None,
    tags: list[str],
    attributes: dict[str, Any] | None = None,
    entity_type: str | None = None,
    location: dict[str, Any] | None = None,
) -> str:
    """Construct a clean search text representation of an item for semantic search embedding.
    
    Combines name, type, headline, prose description, tags, location hints, and custom attributes.
    """
    components: list[str] = [name]
    if entity_type:
        components.append(f"Category: {entity_type}")
    if headline:
        components.append(headline.strip())
    if description:
        components.append(description.strip())
    if tags:
        components.append(f"Tags: {', '.join(tags)}")
    if location:
        loc_parts = [
            f"{k}: {v}"
            for k, v in location.items()
            if v is not None and str(v).strip() and isinstance(v, (str, int, float))
        ]
        if loc_parts:
            components.append(f"Location: {'; '.join(loc_parts)}")
    if attributes:
        attr_parts = [f"{k}: {v}" for k, v in attributes.items() if isinstance(v, (str, int, float))]
        if attr_parts:
            components.append(f"Attributes: {'; '.join(attr_parts)}")

    return " \n".join(components)


async def sync_catalog_embeddings(
    items: list[CatalogItem],
    tenant_id: uuid.UUID,
    embeddings: Any | None,
    vectors: Any | None,
) -> int:
    """Embed and upsert active published catalog items into Pinecone safely."""
    if not items or embeddings is None or vectors is None:
        return 0

    to_index = [
        item
        for item in items
        if item.status == "active" and item.is_published and (item.search_text or item.name)
    ]
    to_remove = [
        str(item.id)
        for item in items
        if item.status != "active" or not item.is_published
    ]

    if to_remove:
        try:
            await vectors.delete_catalog_items(str(tenant_id), to_remove)
        except Exception:
            pass

    if not to_index:
        return 0

    try:
        texts = [(item.search_text or item.name)[:7500] for item in to_index]
        embedded = await embeddings.embed(texts, input_type="passage")
        vector_tuples = [
            (
                f"cat:{item.id}",
                emb.vector,
                {
                    "item_id": str(item.id),
                    "kind": "catalog",
                    "entity_type": (item.entity_type or "").lower(),
                    "tenant_id": str(tenant_id),
                },
            )
            for item, emb in zip(to_index, embedded, strict=True)
        ]
        await vectors.upsert(str(tenant_id), vector_tuples)
        for item in to_index:
            item.embedding_state = "indexed"
        return len(to_index)
    except Exception:
        for item in to_index:
            item.embedding_state = "pending"
        return 0


def to_item_response(item: CatalogItem, tags: list[str]) -> CatalogItemResponse:
    """Map a SQLAlchemy CatalogItem model and its tag list into a CatalogItemResponse schema."""
    return CatalogItemResponse(
        id=str(item.id),
        tenant_id=str(item.tenant_id),
        entity_type=item.entity_type,
        slug=item.slug,
        name=item.name,
        headline=item.headline,
        description=item.description,
        external_ref=item.external_ref,
        attributes=item.attributes or {},
        tags=tags,
        price_state=item.price_state,
        price_min=float(item.price_min) if item.price_min is not None else None,
        price_max=float(item.price_max) if item.price_max is not None else None,
        currency=item.currency,
        availability_state=item.availability_state,
        contact=item.contact or {},
        location=item.location or {},
        media=item.media or [],
        status=item.status,
        is_published=item.is_published,
        embedding_state=item.embedding_state,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


class CatalogService:
    """Coordinates business operations for tenant catalogs, tags, and bulk imports."""

    def __init__(
        self, session: AsyncSession, repo: CatalogRepository | None = None
    ) -> None:
        self.session = session
        self.repo = repo or CatalogRepository(session)

    # -------------------------------------------------------------------------
    # Catalog Item Workflows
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
    ) -> list[CatalogItemResponse]:
        """Fetch catalog items for a tenant and attach their associated tags in a single batch."""
        items = await self.repo.list_items(
            tenant_id=tenant_id,
            entity_type=entity_type,
            status=status,
            is_published=is_published,
            search_query=search_query,
            limit=limit,
            offset=offset,
        )
        if not items:
            return []

        # Batch fetch tags to prevent N+1 database queries
        item_ids = [item.id for item in items]
        tag_map = await self.repo.get_batch_item_tag_names(tenant_id, item_ids)

        return [to_item_response(item, tag_map.get(item.id, [])) for item in items]

    async def get_item(
        self, tenant_id: uuid.UUID, item_id: uuid.UUID
    ) -> CatalogItemResponse:
        """Fetch an individual catalog item by ID."""
        item = await self.repo.get_item(tenant_id, item_id)
        if item is None:
            raise NotFound("catalog_item", str(item_id))

        tags = await self.repo.get_item_tag_names(tenant_id, item_id)
        return to_item_response(item, tags)

    async def create_item(
        self,
        tenant_id: uuid.UUID,
        payload: CatalogItemCreate,
        embeddings: Any | None = None,
        vectors: Any | None = None,
    ) -> CatalogItemResponse:
        """Create a new catalog item with automated slugification and search text synthesis."""
        # 1. Generate unique slug
        base_slug = payload.slug.strip() if payload.slug else slugify_name(payload.name)
        candidate_slug = base_slug
        for attempt in range(50):
            if not await self.repo.is_slug_taken(tenant_id, candidate_slug):
                break
            candidate_slug = f"{base_slug[:235]}-{uuid.uuid4().hex[:6]}"
        else:
            raise ValidationFailed("Could not derive a unique slug for this item name.")

        # 2. Build search text for vector embeddings
        search_text = build_search_text(
            name=payload.name,
            headline=payload.headline,
            description=payload.description,
            tags=payload.tags,
            attributes=payload.attributes,
            entity_type=payload.entity_type,
            location=payload.location,
        )

        # 3. Persist item via repository
        item = await self.repo.create_item(
            tenant_id=tenant_id,
            entity_type=payload.entity_type,
            name=payload.name,
            slug=candidate_slug,
            headline=payload.headline,
            description=payload.description,
            attributes=payload.attributes,
            price_state=payload.price_state,
            price_min=Decimal(str(payload.price_min)) if payload.price_min is not None else None,
            price_max=Decimal(str(payload.price_max)) if payload.price_max is not None else None,
            currency=payload.currency,
            availability_state=payload.availability_state,
            contact=payload.contact,
            location=payload.location,
            media=payload.media,
            search_text=search_text,
            status=payload.status,
            is_published=payload.is_published,
            external_ref=payload.external_ref,
        )

        # 4. Synchronize tags if provided
        if payload.tags:
            await self.repo.sync_item_tags(tenant_id, item.id, payload.tags)

        await sync_catalog_embeddings([item], tenant_id, embeddings, vectors)
        await self.session.flush()
        await self.session.refresh(item)
        return to_item_response(item, payload.tags)

    async def update_item(
        self,
        tenant_id: uuid.UUID,
        item_id: uuid.UUID,
        payload: CatalogItemUpdate,
        embeddings: Any | None = None,
        vectors: Any | None = None,
    ) -> CatalogItemResponse:
        """Partially update an existing catalog item and re-index search text if needed."""
        item = await self.repo.get_item(tenant_id, item_id)
        if item is None:
            raise NotFound("catalog_item", str(item_id))

        # Check and update slug if name or slug changed
        if payload.slug is not None:
            candidate_slug = payload.slug.strip()
            if await self.repo.is_slug_taken(tenant_id, candidate_slug, exclude_id=item.id):
                raise ValidationFailed(f"Slug '{candidate_slug}' is already taken.")
            item.slug = candidate_slug

        # Update core fields if explicitly provided
        if payload.name is not None:
            item.name = payload.name
        if payload.entity_type is not None:
            item.entity_type = payload.entity_type
        if payload.headline is not None:
            item.headline = payload.headline
        if payload.description is not None:
            item.description = payload.description
        if payload.attributes is not None:
            item.attributes = payload.attributes
        if payload.price_state is not None:
            item.price_state = payload.price_state
        if payload.price_min is not None:
            item.price_min = Decimal(str(payload.price_min))
        if payload.price_max is not None:
            item.price_max = Decimal(str(payload.price_max))
        if payload.currency is not None:
            item.currency = payload.currency
        if payload.availability_state is not None:
            item.availability_state = payload.availability_state
        if payload.contact is not None:
            item.contact = payload.contact
        if payload.location is not None:
            item.location = payload.location
        if payload.media is not None:
            item.media = payload.media
        if payload.status is not None:
            item.status = payload.status
        if payload.is_published is not None:
            item.is_published = payload.is_published
        if payload.external_ref is not None:
            item.external_ref = payload.external_ref

        # Update tags if provided
        if payload.tags is not None:
            await self.repo.sync_item_tags(tenant_id, item.id, payload.tags)
            current_tags = payload.tags
        else:
            current_tags = await self.repo.get_item_tag_names(tenant_id, item.id)

        # Re-synthesize search text
        item.search_text = build_search_text(
            name=item.name,
            headline=item.headline,
            description=item.description,
            tags=current_tags,
            attributes=item.attributes,
            entity_type=item.entity_type,
            location=item.location,
        )
        item.embedding_state = "pending"
        await sync_catalog_embeddings([item], tenant_id, embeddings, vectors)

        await self.session.flush()
        await self.session.refresh(item)
        return to_item_response(item, current_tags)

    async def delete_item(
        self,
        tenant_id: uuid.UUID,
        item_id: uuid.UUID,
        vectors: Any | None = None,
    ) -> None:
        """Permanently delete a catalog item, its Pinecone vector, and tag relationships."""
        item = await self.repo.get_item(tenant_id, item_id)
        if item is None:
            raise NotFound("catalog_item", str(item_id))

        if vectors is not None:
            try:
                await vectors.delete_catalog_items(str(tenant_id), [str(item.id)])
            except Exception:
                pass
        await self.repo.delete_item(item)

    async def reindex_catalog(
        self,
        tenant_id: uuid.UUID,
        embeddings: Any | None,
        vectors: Any | None,
    ) -> int:
        """Re-build search_text and re-index all published catalog items for a tenant."""
        items = list(await self.repo.list_items(tenant_id=tenant_id, status="active", is_published=True, limit=500))
        if not items:
            return 0
        tag_map = await self.repo.get_batch_item_tag_names(tenant_id, [it.id for it in items])
        for item in items:
            item.search_text = build_search_text(
                name=item.name,
                headline=item.headline,
                description=item.description,
                tags=tag_map.get(item.id, []),
                attributes=item.attributes,
                entity_type=item.entity_type,
                location=item.location,
            )
        indexed = await sync_catalog_embeddings(items, tenant_id, embeddings, vectors)
        await self.session.flush()
        return indexed

    # -------------------------------------------------------------------------
    # Tag Workflows
    # -------------------------------------------------------------------------

    async def list_tags(
        self, tenant_id: uuid.UUID, entity_type: str | None = None
    ) -> list[TagResponse]:
        """Fetch all tags defined for this tenant."""
        tags = await self.repo.list_tags(tenant_id, entity_type)
        return [
            TagResponse(
                id=str(tag.id),
                tenant_id=str(tag.tenant_id),
                name=tag.name,
                slug=tag.slug,
                entity_type=tag.entity_type,
                synonyms=list(tag.synonyms or []),
                created_at=tag.created_at,
            )
            for tag in tags
        ]

    async def create_tag(self, tenant_id: uuid.UUID, payload: TagCreate) -> TagResponse:
        """Create or return an existing tag by name."""
        clean_name = payload.name.strip()
        slug = payload.slug.strip() if payload.slug else slugify_name(clean_name)
        tag = await self.repo.get_or_create_tag(
            tenant_id=tenant_id,
            name=clean_name,
            slug=slug,
            entity_type=payload.entity_type,
        )
        if payload.synonyms:
            tag.synonyms = list(set(list(tag.synonyms or []) + payload.synonyms))
            await self.session.flush()

        return TagResponse(
            id=str(tag.id),
            tenant_id=str(tag.tenant_id),
            name=tag.name,
            slug=tag.slug,
            entity_type=tag.entity_type,
            synonyms=list(tag.synonyms or []),
            created_at=tag.created_at,
        )

    # -------------------------------------------------------------------------
    # Spreadsheet Bulk Import Workflows
    # -------------------------------------------------------------------------

    async def upload_for_import(
        self,
        tenant_id: uuid.UUID,
        filename: str,
        data: bytes,
        user_id: uuid.UUID | None = None,
    ) -> ImportUploadResponse:
        """Parse an uploaded spreadsheet and initialize an IngestionJob."""
        # 1. Validate file extension and size
        ext = filename.strip().lower()
        suffix = ext[ext.rfind(".") :] if "." in ext else ""
        if suffix not in ALLOWED_UPLOAD_SUFFIXES:
            raise ValidationFailed(
                f"File format '{suffix}' is not supported. Please upload a .csv, .tsv, or .xlsx file."
            )
        if len(data) > MAX_UPLOAD_BYTES:
            raise ValidationFailed("Upload exceeds maximum allowed size of 10 MB.")

        # 2. Parse file into header and rows
        parsed = parse_upload(filename, data)

        # 3. Propose initial column mapping using heuristics
        mapping = heuristic_mapping(parsed)

        # 4. Create tracking job via repository
        job = await self.repo.create_ingestion_job(
            tenant_id=tenant_id,
            source_type=suffix.lstrip("."),
            source_ref=filename,
            total_rows=len(parsed.rows),
            column_mapping=mapping.model_dump(),
            created_by=user_id,
        )

        return ImportUploadResponse(
            job_id=str(job.id),
            source_type=job.source_type,
            filename=filename,
            total_rows=len(parsed.rows),
            headers=parsed.header,
            proposed_mapping=mapping.to_frontend(),
            sample_rows=parsed.rows[:PREVIEW_ROWS],
        )

    async def preview_import(
        self,
        tenant_id: uuid.UUID,
        job_id: uuid.UUID,
        mapping_data: dict[str, Any],
        raw_file_bytes: bytes | None = None,
    ) -> ImportPreviewResponse:
        """Generate a preview of rows to be imported based on the proposed/user-corrected mapping."""
        job = await self.repo.get_ingestion_job(tenant_id, job_id)
        if job is None:
            raise NotFound("ingestion_job", str(job_id))

        column_mapping = parse_mapping_json(mapping_data)

        # If raw file is not re-sent, construct preview from job state
        samples: list[dict[str, Any]] = []
        warnings: list[str] = []

        if "name" not in column_mapping.fields_used():
            warnings.append("No column is mapped to 'Name'. Every item must have a name.")

        return ImportPreviewResponse(
            job_id=str(job.id),
            entity_type=column_mapping.entity_type or "product",
            mapping=column_mapping.to_frontend(),
            total_rows=job.total_rows,
            created_estimate=job.total_rows,
            updated_estimate=0,
            samples=samples,
            warnings=warnings,
            rejected=[],
        )

    async def list_import_jobs(
        self, tenant_id: uuid.UUID, limit: int = 20
    ) -> list[ImportJobResponse]:
        """Fetch import history for the tenant."""
        jobs = await self.repo.list_ingestion_jobs(tenant_id, limit=limit)
        return [
            ImportJobResponse(
                id=str(job.id),
                source_type=job.source_type,
                filename=job.source_ref,
                status=job.status,
                entity_type=job.vertical_pack_slug,
                total_rows=job.total_rows,
                processed_rows=job.processed_rows,
                created_rows=job.created_rows,
                updated_rows=job.updated_rows,
                rejected_rows=job.rejected_rows,
                error=job.error,
                created_at=job.created_at,
            )
            for job in jobs
        ]
