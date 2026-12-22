"""FastAPI route definitions for knowledge base management, crawling, and document extraction.

All endpoints enforce tenant isolation using `admin_session_dep`.
Supports both `/v1/admin/...` and `/admin/...` path conventions for seamless frontend compatibility.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile

from app.api.deps import admin_session_dep as admin_session
from app.api.deps import claims_dep, llm_router_dep
from app.features.knowledge.schemas import (
    ChunkResponse,
    CrawlRequest,
    DocumentCreateRequest,
    DocumentResponse,
    DocumentUpdateRequest,
    IngestResultResponse,
)
from app.features.knowledge.service import KnowledgeService

router = APIRouter(tags=["knowledge"])


# -----------------------------------------------------------------------------
# Knowledge Base Management
# -----------------------------------------------------------------------------

@router.get("/v1/admin/knowledge", response_model=list[DocumentResponse])
@router.get("/admin/knowledge", response_model=list[DocumentResponse])
async def list_documents(
    session: admin_session,
    claims: claims_dep,
    status: Annotated[str | None, Query(description="Filter by document status ('active', 'archived')")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[DocumentResponse]:
    """List knowledge documents and their chunk indexing progress for the tenant."""
    service = KnowledgeService(session)
    return await service.list_documents(
        tenant_id=claims.tenant_id, status=status, limit=limit, offset=offset
    )


@router.post("/v1/admin/knowledge", response_model=IngestResultResponse, status_code=201)
@router.post("/admin/knowledge", response_model=IngestResultResponse, status_code=201)
async def ingest_document(
    payload: DocumentCreateRequest,
    request: Request,
    session: admin_session,
    claims: claims_dep,
) -> IngestResultResponse:
    """Store text in the knowledge base, partition into sentence chunks, and embed in vector store."""
    service = KnowledgeService(session)
    embeddings = getattr(request.app.state, "embeddings", None)
    vectors = getattr(request.app.state, "vectors", None)

    result = await service.ingest_text(
        tenant_id=claims.tenant_id,
        title=payload.title,
        text=payload.text,
        source_type=payload.source_type,
        source_ref=payload.source_ref,
        embeddings=embeddings,
        vectors=vectors,
    )
    await session.commit()
    return result


@router.post("/v1/admin/knowledge/upload", response_model=IngestResultResponse, status_code=201)
@router.post("/admin/knowledge/upload", response_model=IngestResultResponse, status_code=201)
async def upload_document(
    request: Request,
    session: admin_session,
    claims: claims_dep,
    file: UploadFile = File(...),
) -> IngestResultResponse:
    """Upload a file (PDF, CSV, TXT, HTML, JSON) to parse, chunk, and index."""
    file_bytes = await file.read()
    filename = file.filename or "uploaded_document"

    service = KnowledgeService(session)
    embeddings = getattr(request.app.state, "embeddings", None)
    vectors = getattr(request.app.state, "vectors", None)

    result = await service.ingest_file(
        tenant_id=claims.tenant_id,
        filename=filename,
        file_bytes=file_bytes,
        embeddings=embeddings,
        vectors=vectors,
    )
    await session.commit()
    return result


@router.get("/v1/admin/knowledge/chunks", response_model=list[ChunkResponse])
@router.get("/admin/knowledge/chunks", response_model=list[ChunkResponse])
async def list_chunks(
    session: admin_session,
    claims: claims_dep,
    document_id: Annotated[uuid.UUID | None, Query(description="Filter chunks by parent document ID")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ChunkResponse]:
    """Fetch text chunks for inspection or eval review."""
    service = KnowledgeService(session)
    return await service.list_chunks(
        tenant_id=claims.tenant_id,
        document_id=document_id,
        limit=limit,
        offset=offset,
    )


@router.get("/v1/admin/knowledge/{document_id}", response_model=DocumentResponse)
@router.get("/admin/knowledge/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: uuid.UUID,
    session: admin_session,
    claims: claims_dep,
) -> DocumentResponse:
    """Fetch details of a single knowledge document."""
    service = KnowledgeService(session)
    return await service.get_document(tenant_id=claims.tenant_id, document_id=document_id)


@router.put("/v1/admin/knowledge/{document_id}", response_model=DocumentResponse)
@router.patch("/v1/admin/knowledge/{document_id}", response_model=DocumentResponse)
@router.put("/admin/knowledge/{document_id}", response_model=DocumentResponse)
@router.patch("/admin/knowledge/{document_id}", response_model=DocumentResponse)
async def update_document(
    document_id: uuid.UUID,
    payload: DocumentUpdateRequest,
    request: Request,
    session: admin_session,
    claims: claims_dep,
) -> DocumentResponse:
    """Update knowledge document title/text, regenerate chunks, and refresh vector embeddings."""
    service = KnowledgeService(session)
    updated = await service.update_document(
        tenant_id=claims.tenant_id,
        document_id=document_id,
        title=payload.title,
        text=payload.text,
        embeddings=getattr(request.app.state, "embeddings", None),
        vectors=getattr(request.app.state, "vectors", None),
    )
    await session.commit()
    return updated


@router.delete("/v1/admin/knowledge/{document_id}", status_code=204)
@router.delete("/admin/knowledge/{document_id}", status_code=204)
async def delete_document(
    document_id: uuid.UUID,
    request: Request,
    session: admin_session,
    claims: claims_dep,
) -> None:
    """Permanently delete a document and purge its corresponding vectors from Pinecone."""
    service = KnowledgeService(session)
    vectors = getattr(request.app.state, "vectors", None)

    await service.delete_document(
        tenant_id=claims.tenant_id,
        document_id=document_id,
        vectors=vectors,
    )
    await session.commit()


# -----------------------------------------------------------------------------
# Website Crawling & Multimodal Document Extraction
# -----------------------------------------------------------------------------

@router.post("/v1/admin/crawl")
@router.post("/admin/crawl")
@router.post("/v1/admin/knowledge/crawl")
async def crawl_website(
    payload: CrawlRequest,
    session: admin_session,
    claims: claims_dep,
    llm: llm_router_dep,
) -> dict[str, Any]:
    """Crawl a website and use LLM to discover business offerings, actions, and knowledge."""
    service = KnowledgeService(session)
    try:
        return await service.crawl_and_extract(
            url=payload.url,
            tier=payload.tier,
            llm=llm,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not crawl or extract data from {payload.url}: {str(exc)}",
        )


@router.post("/v1/admin/extract-upload")
@router.post("/admin/extract-upload")
@router.post("/v1/admin/knowledge/extract-upload")
async def extract_upload(
    session: admin_session,
    claims: claims_dep,
    llm: llm_router_dep,
    file: UploadFile = File(...),
    tier: Literal["fast", "strong"] = Form("fast"),
) -> dict[str, Any]:
    """Extract business ontology and factual knowledge from an uploaded file."""
    service = KnowledgeService(session)
    content = await file.read()
    filename = file.filename or "uploaded_document"
    try:
        return await service.extract_from_document(
            filename=filename,
            content=content,
            tier=tier,
            llm=llm,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Could not process document {filename}: {str(exc)}",
        )
