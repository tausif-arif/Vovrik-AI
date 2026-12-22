"""Pydantic request and response schemas for the knowledge domain."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


SourceTypeLiteral = Literal["manual", "url", "pdf", "html", "csv", "menu"]


class DocumentCreateRequest(BaseModel):
    """Payload to ingest a manual text document into the knowledge base."""

    model_config = ConfigDict(extra="ignore")

    title: str = Field(min_length=1, max_length=512, description="Human-readable document title")
    text: str = Field(min_length=20, max_length=500_000, description="Full raw document text to chunk and index")
    source_type: SourceTypeLiteral = "manual"
    source_ref: str | None = Field(default=None, max_length=2048, description="Origin URL or filename")


class DocumentUpdateRequest(BaseModel):
    """Payload to update an existing knowledge document's title or text."""

    model_config = ConfigDict(extra="ignore")

    title: str | None = Field(default=None, min_length=1, max_length=512)
    text: str = Field(min_length=10, max_length=500_000)


class DocumentResponse(BaseModel):
    """View of a knowledge document including aggregated chunk statistics."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    source_type: str
    source_ref: str | None = None
    raw_text: str | None = None
    status: str
    checksum: str | None = None
    chunks: int = 0
    indexed: int = 0
    created_at: datetime


class ChunkResponse(BaseModel):
    """Individual text chunk partitioned from a parent knowledge document."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    ordinal: int
    content: str
    embedding_state: str
    embedding_version: int | None = None
    token_count: int | None = None
    created_at: datetime


class IngestResultResponse(BaseModel):
    """Outcome of document text ingestion and vector indexing."""

    id: str
    title: str
    created: bool
    chunks_indexed: int
    note: str


class CrawlRequest(BaseModel):
    """Payload to trigger website URL crawling."""

    model_config = ConfigDict(extra="ignore")

    url: str = Field(min_length=1, max_length=2048, description="Website URL to crawl (e.g. https://example.com)")
    tier: Literal["fast", "strong"] = "fast"
    max_pages: int = Field(default=10, ge=1, le=50, description="Maximum number of pages to follow")


class CrawlResponse(BaseModel):
    """Result of crawling a website and extracting business knowledge."""

    url: str
    pages_crawled: list[dict[str, str]] = Field(default_factory=list)
    document_id: str | None = None
    chunks_indexed: int = 0
    summary: str | None = None
