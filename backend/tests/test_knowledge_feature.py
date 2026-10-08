"""Unit and integration tests for the features/knowledge module."""

import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.knowledge.models import KnowledgeDocument, KnowledgeChunk
from app.features.knowledge.repository import KnowledgeRepository
from app.features.knowledge.service import KnowledgeService, calculate_checksum
from app.services.ingest import chunk_text


def test_knowledge_text_chunking():
    """Verify sentence-boundary chunking and abbreviation preservation."""
    text = (
        "Welcome to Sunset Resort. Dr. Smith founded the resort in 1995. "
        "Our check-in time is 3:00 PM and check-out is 11:00 AM. "
        "We offer complimentary breakfast and high-speed Wi-Fi throughout the property."
    )
    chunks = chunk_text(text)
    assert len(chunks) >= 1
    # Check that "Dr. Smith" wasn't improperly broken across chunks
    all_content = " ".join(c.content for c in chunks)
    assert "Dr. Smith" in all_content

    digest = calculate_checksum(text)
    assert len(digest) == 64
    assert digest == calculate_checksum(text)


@pytest.mark.asyncio
async def test_knowledge_repository_crud(db_session: AsyncSession, make_tenant):
    """Test repository level document creation, chunking, and aggregations."""
    tenant = await make_tenant(name="Knowledge Repo Tenant", slug="knowledge-repo-tenant")
    repo = KnowledgeRepository(db_session)

    # 1. Create document
    doc = await repo.create_document(
        tenant_id=tenant.id,
        title="Resort Policies FAQ",
        text="All cancellations must be made 48 hours prior to arrival for a full refund.",
        source_type="manual",
        checksum="test-digest-123",
    )
    assert doc.id is not None
    assert doc.title == "Resort Policies FAQ"

    # 2. Checksum idempotency lookup
    found = await repo.get_document_by_checksum(tenant.id, "test-digest-123")
    assert found is not None
    assert found.id == doc.id

    # 3. Create Chunks
    chunks_data = [
        (0, "All cancellations must be made 48 hours prior to arrival."),
        (1, "Late cancellations incur a one-night fee."),
    ]
    created_chunks = await repo.create_chunks(tenant.id, doc.id, chunks_data)
    assert len(created_chunks) == 2

    # 4. List chunks
    chunks = await repo.list_chunks(tenant.id, document_id=doc.id)
    assert len(chunks) == 2
    assert chunks[0].ordinal == 0

    # 5. Mark chunks as indexed
    await repo.mark_chunks_indexed([c.id for c in created_chunks], embedding_version=1)

    # 6. List documents with chunk counts
    docs_summary = await repo.list_documents(tenant.id)
    assert len(docs_summary) == 1
    doc_row, total_chunks, indexed_chunks = docs_summary[0]
    assert doc_row.id == doc.id
    assert total_chunks == 2
    assert indexed_chunks == 2


@pytest.mark.asyncio
async def test_knowledge_service_workflows(db_session: AsyncSession, make_tenant):
    """Test service level ingestion, idempotency, and document deletion."""
    tenant = await make_tenant(name="Knowledge Service Tenant", slug="knowledge-service-tenant")
    service = KnowledgeService(db_session)

    # 1. Ingest document
    sample_text = (
        "Our swimming pool is open daily from 6:00 AM to 10:00 PM. "
        "Pool towels are provided complimentary at the towel station. "
        "Children under 12 must be accompanied by an adult at all times."
    )
    result = await service.ingest_text(
        tenant_id=tenant.id,
        title="Pool & Amenities Guide",
        text=sample_text,
    )
    assert result.created is True
    assert result.title == "Pool & Amenities Guide"

    # 2. Re-ingest exact same content -> Idempotent response
    duplicate_result = await service.ingest_text(
        tenant_id=tenant.id,
        title="Duplicate Pool Guide",
        text=sample_text,
    )
    assert duplicate_result.created is False
    assert duplicate_result.id == result.id

    # 3. List documents via service
    docs = await service.list_documents(tenant.id)
    assert len(docs) == 1
    assert docs[0].id == result.id
    assert docs[0].chunks >= 1

    # 4. Delete document
    doc_uuid = uuid.UUID(result.id)
    await service.delete_document(tenant.id, doc_uuid)

    remaining_docs = await service.list_documents(tenant.id)
    assert len(remaining_docs) == 0

    # 5. Multimodal Document Extraction fallback shape
    extracted_data = await service.extract_from_document(
        filename="hotel_menu.txt",
        content=b"Sunset Resort Breakfast Menu: Pancakes $12, Coffee $4, Omelette $14.",
        llm=None,
    )
    assert extracted_data["business_name"] == "hotel_menu.txt"
    assert "Sunset Resort Breakfast Menu" in extracted_data["extracted_text"]
    assert "greeting" in extracted_data
    assert "chips" in extracted_data
