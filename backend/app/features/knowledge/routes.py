"""FastAPI route definitions for knowledge base management.

Endpoints are mounted under `/v1/admin/knowledge`.
All endpoints enforce tenant isolation using `admin_session_dep`.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Query, Request, UploadFile

from app.api.deps import admin_session_dep as admin_session
from app.api.deps import claims_dep
from app.features.knowledge.schemas import (
    ChunkResponse,
    DocumentCreateRequest,
    DocumentResponse,
    IngestResultResponse,
)
from app.features.knowledge.service import KnowledgeService

router = APIRouter(prefix="/v1/admin/knowledge", tags=["knowledge"])


@router.get("", response_model=list[DocumentResponse])
@router.get("/", response_model=list[DocumentResponse])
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


@router.post("", response_model=IngestResultResponse, status_code=201)
@router.post("/", response_model=IngestResultResponse, status_code=201)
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


@router.post("/upload", response_model=IngestResultResponse, status_code=201)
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


@router.get("/chunks", response_model=list[ChunkResponse])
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


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: uuid.UUID,
    session: admin_session,
    claims: claims_dep,
) -> DocumentResponse:
    """Fetch details of a single knowledge document."""
    service = KnowledgeService(session)
    return await service.get_document(tenant_id=claims.tenant_id, document_id=document_id)


@router.delete("/{document_id}", status_code=204)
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
