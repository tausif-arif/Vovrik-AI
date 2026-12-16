"""FastAPI route definitions for tenant catalog management and spreadsheet ingestion.

All endpoints are mounted under `/v1/admin/catalog`.
Every route is protected by `admin_session_dep` which automatically scopes the database
session to the authenticated tenant and enforces RLS isolation.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import admin_session_dep as admin_session
from app.api.deps import claims_dep
from app.features.catalog.schemas import (
    CatalogItemCreate,
    CatalogItemResponse,
    CatalogItemUpdate,
    ImportConfirmResponse,
    ImportJobResponse,
    ImportPreviewRequest,
    ImportPreviewResponse,
    ImportUploadResponse,
    TagCreate,
    TagResponse,
)
from app.features.catalog.service import CatalogService

router = APIRouter(prefix="/v1/admin/catalog", tags=["catalog"])


# -----------------------------------------------------------------------------
# Catalog Item CRUD Endpoints
# -----------------------------------------------------------------------------

@router.get("", response_model=list[CatalogItemResponse])
@router.get("/", response_model=list[CatalogItemResponse])
async def list_catalog_items(
    session: admin_session,
    claims: claims_dep,
    entity_type: Annotated[str | None, Query(description="Filter by item type (e.g. room, tour, product)")] = None,
    status: Annotated[str | None, Query(description="Filter by status ('active', 'draft', 'archived')")] = None,
    is_published: Annotated[bool | None, Query(description="Filter by publication state")] = None,
    search: Annotated[str | None, Query(description="Search item name")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[CatalogItemResponse]:
    """Retrieve catalog items for the tenant with pagination and optional filters."""
    service = CatalogService(session)
    return await service.list_items(
        tenant_id=claims.tenant_id,
        entity_type=entity_type,
        status=status,
        is_published=is_published,
        search_query=search,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=CatalogItemResponse, status_code=201)
@router.post("/", response_model=CatalogItemResponse, status_code=201)
async def create_catalog_item(
    payload: CatalogItemCreate,
    request: Request,
    session: admin_session,
    claims: claims_dep,
) -> CatalogItemResponse:
    """Create a new catalog item, generate its vector search text, and commit."""
    service = CatalogService(session)
    item = await service.create_item(
        tenant_id=claims.tenant_id,
        payload=payload,
        embeddings=getattr(request.app.state, "embeddings", None),
        vectors=getattr(request.app.state, "vectors", None),
    )
    await session.commit()
    return item


@router.post("/reindex")
async def reindex_catalog(
    request: Request,
    session: admin_session,
    claims: claims_dep,
) -> dict[str, int]:
    """Re-index all active catalog items for this tenant into Pinecone."""
    service = CatalogService(session)
    indexed = await service.reindex_catalog(
        tenant_id=claims.tenant_id,
        embeddings=getattr(request.app.state, "embeddings", None),
        vectors=getattr(request.app.state, "vectors", None),
    )
    await session.commit()
    return {"indexed": indexed}


@router.get("/tags", response_model=list[TagResponse])
async def list_tags(
    session: admin_session,
    claims: claims_dep,
    entity_type: Annotated[str | None, Query(description="Filter tags by entity type")] = None,
) -> list[TagResponse]:
    """List all tags registered for the tenant."""
    service = CatalogService(session)
    return await service.list_tags(tenant_id=claims.tenant_id, entity_type=entity_type)


@router.post("/tags", response_model=TagResponse, status_code=201)
async def create_tag(
    payload: TagCreate,
    session: admin_session,
    claims: claims_dep,
) -> TagResponse:
    """Create or retrieve a tag and persist changes."""
    service = CatalogService(session)
    tag = await service.create_tag(tenant_id=claims.tenant_id, payload=payload)
    await session.commit()
    return tag


@router.get("/{item_id}", response_model=CatalogItemResponse)
async def get_catalog_item(
    item_id: uuid.UUID,
    session: admin_session,
    claims: claims_dep,
) -> CatalogItemResponse:
    """Retrieve details for a single catalog item."""
    service = CatalogService(session)
    return await service.get_item(tenant_id=claims.tenant_id, item_id=item_id)


@router.put("/{item_id}", response_model=CatalogItemResponse)
@router.patch("/{item_id}", response_model=CatalogItemResponse)
async def update_catalog_item(
    item_id: uuid.UUID,
    payload: CatalogItemUpdate,
    request: Request,
    session: admin_session,
    claims: claims_dep,
) -> CatalogItemResponse:
    """Update fields on a catalog item, regenerate search text if needed, and commit."""
    service = CatalogService(session)
    updated = await service.update_item(
        tenant_id=claims.tenant_id,
        item_id=item_id,
        payload=payload,
        embeddings=getattr(request.app.state, "embeddings", None),
        vectors=getattr(request.app.state, "vectors", None),
    )
    await session.commit()
    return updated


@router.delete("/{item_id}", status_code=204)
async def delete_catalog_item(
    item_id: uuid.UUID,
    request: Request,
    session: admin_session,
    claims: claims_dep,
) -> None:
    """Permanently delete a catalog item and associated tag links."""
    service = CatalogService(session)
    await service.delete_item(
        tenant_id=claims.tenant_id,
        item_id=item_id,
        vectors=getattr(request.app.state, "vectors", None),
    )
    await session.commit()


# -----------------------------------------------------------------------------
# Bulk Spreadsheet Ingestion Endpoints
# -----------------------------------------------------------------------------

@router.post("/import/upload", response_model=ImportUploadResponse)
async def upload_for_import(
    session: admin_session,
    claims: claims_dep,
    file: UploadFile = File(...),
) -> ImportUploadResponse:
    """Upload a spreadsheet (CSV, TSV, XLSX) to parse headers and propose column mappings."""
    data = await file.read()
    filename = file.filename or "upload.csv"
    service = CatalogService(session)
    result = await service.upload_for_import(
        tenant_id=claims.tenant_id,
        filename=filename,
        data=data,
        user_id=claims.user_id,
    )
    await session.commit()
    return result


@router.post("/import/{job_id}/preview", response_model=ImportPreviewResponse)
@router.post("/import/preview", response_model=ImportPreviewResponse)
async def preview_import(
    payload: ImportPreviewRequest,
    session: admin_session,
    claims: claims_dep,
    job_id: uuid.UUID | None = None,
) -> ImportPreviewResponse:
    """Preview mapped rows and check for column warnings before committing."""
    effective_job_id = job_id or uuid.uuid4()
    service = CatalogService(session)
    return await service.preview_import(
        tenant_id=claims.tenant_id,
        job_id=effective_job_id,
        mapping_data=payload.mapping if isinstance(payload.mapping, dict) else payload.mapping.model_dump(),
    )


@router.get("/import", response_model=list[ImportJobResponse])
@router.get("/import/jobs", response_model=list[ImportJobResponse])
async def list_import_jobs(
    session: admin_session,
    claims: claims_dep,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> list[ImportJobResponse]:
    """Retrieve recent spreadsheet ingestion job history for the tenant."""
    service = CatalogService(session)
    return await service.list_import_jobs(tenant_id=claims.tenant_id, limit=limit)
