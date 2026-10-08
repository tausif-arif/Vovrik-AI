"""Pydantic data schemas for catalog items, tags, and spreadsheet imports.

This module defines validation schemas for:
1. Catalog Items: Create, Update, and Response views.
2. Tags: Create and Response views.
3. Spreadsheet Ingestion: Upload, Mapping, Preview, Confirm, and Job status views.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


# -----------------------------------------------------------------------------
# Common Literals & Constants
# -----------------------------------------------------------------------------

PriceStateLiteral = Literal["live", "on_request", "unknown", "stale"]
AvailabilityStateLiteral = Literal["available", "limited", "unavailable", "unknown"]
ItemStatusLiteral = Literal["active", "draft", "archived"]

IGNORED = "ignore"
CANONICAL_FIELD_NAMES: frozenset[str] = frozenset(
    {
        "name",
        "headline",
        "description",
        "entity_type",
        "external_ref",
        "price_min",
        "price_max",
        "currency",
        "availability",
        "tags",
        "location",
        "phone",
        "whatsapp",
        "email",
        "url",
        "image_url",
    }
) | {IGNORED}


# -----------------------------------------------------------------------------
# Catalog Item Schemas
# -----------------------------------------------------------------------------

class CatalogItemCreate(BaseModel):
    """Payload to create a new item in the catalog."""

    model_config = ConfigDict(extra="ignore")

    entity_type: str = Field(min_length=1, max_length=64, description="E.g. stay, tour, product, service")
    name: str = Field(min_length=1, max_length=255, description="Item title")
    slug: str | None = Field(default=None, max_length=255, description="URL-friendly identifier")
    headline: str | None = Field(default=None, max_length=512, description="Short summary/subtitle")
    description: str | None = Field(default=None, max_length=20_000, description="Full description")
    attributes: dict[str, Any] = Field(default_factory=dict, description="Custom JSON key-values")
    tags: list[str] = Field(default_factory=list, max_length=40, description="Item tag labels")
    price_state: PriceStateLiteral = "unknown"
    price_min: float | None = Field(default=None, ge=0)
    price_max: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=3)
    availability_state: AvailabilityStateLiteral = "unknown"
    contact: dict[str, Any] = Field(default_factory=dict)
    location: dict[str, Any] = Field(default_factory=dict)
    media: list[dict[str, Any]] = Field(default_factory=list, max_length=24)
    status: ItemStatusLiteral = "active"
    is_published: bool = True
    external_ref: str | None = Field(default=None, max_length=255)


class CatalogItemUpdate(BaseModel):
    """Payload to partially update an existing item in the catalog."""

    model_config = ConfigDict(extra="ignore")

    entity_type: str | None = Field(default=None, min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    slug: str | None = Field(default=None, max_length=255)
    headline: str | None = Field(default=None, max_length=512)
    description: str | None = Field(default=None, max_length=20_000)
    attributes: dict[str, Any] | None = None
    tags: list[str] | None = None
    price_state: PriceStateLiteral | None = None
    price_min: float | None = Field(default=None, ge=0)
    price_max: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=3)
    availability_state: AvailabilityStateLiteral | None = None
    contact: dict[str, Any] | None = None
    location: dict[str, Any] | None = None
    media: list[dict[str, Any]] | None = None
    status: ItemStatusLiteral | None = None
    is_published: bool | None = None
    external_ref: str | None = Field(default=None, max_length=255)


class CatalogItemResponse(BaseModel):
    """Detailed view of a catalog item returned to clients."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    entity_type: str
    slug: str
    name: str
    headline: str | None = None
    description: str | None = None
    external_ref: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    price_state: str
    price_min: float | None = None
    price_max: float | None = None
    currency: str | None = None
    availability_state: str
    contact: dict[str, Any] = Field(default_factory=dict)
    location: dict[str, Any] = Field(default_factory=dict)
    media: list[dict[str, Any]] = Field(default_factory=list)
    status: str
    is_published: bool
    embedding_state: str
    created_at: datetime
    updated_at: datetime | None = None


# -----------------------------------------------------------------------------
# Tag Schemas
# -----------------------------------------------------------------------------

class TagCreate(BaseModel):
    """Payload to create a new tag."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=128)
    slug: str | None = Field(default=None, max_length=128)
    entity_type: str | None = Field(default=None, max_length=64)
    synonyms: list[str] = Field(default_factory=list, max_length=20)


class TagResponse(BaseModel):
    """View of a tag returned to clients."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    name: str
    slug: str
    entity_type: str | None = None
    synonyms: list[str] = Field(default_factory=list)
    created_at: datetime


# -----------------------------------------------------------------------------
# Spreadsheet Ingestion Schemas
# -----------------------------------------------------------------------------

class MappedField(BaseModel):
    """Mapping decision for a single column."""

    model_config = ConfigDict(extra="ignore")

    field: str
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    confirmed_by_user: bool = False

    @field_validator("field")
    @classmethod
    def _validate_field(cls, value: str) -> str:
        if value not in CANONICAL_FIELD_NAMES:
            raise ValueError(
                f'"{value}" is not a recognised field. Use one of: '
                f"{', '.join(sorted(CANONICAL_FIELD_NAMES - {IGNORED}))} or 'ignore'."
            )
        return value


class ColumnMapping(BaseModel):
    """Mapping of sheet column names to canonical catalog fields."""

    model_config = ConfigDict(extra="ignore")

    columns: dict[str, MappedField] = Field(default_factory=dict)
    entity_type: str | None = Field(default=None, max_length=64)
    default_currency: str | None = Field(default=None, max_length=3)


class ImportUploadResponse(BaseModel):
    """Result of uploading a spreadsheet file for import."""

    job_id: str
    source_type: str
    filename: str | None = None
    total_rows: int
    headers: list[str] = Field(default_factory=list)
    proposed_mapping: dict[str, Any] = Field(default_factory=dict)
    sample_rows: list[dict[str, Any]] = Field(default_factory=list)


class ImportPreviewRequest(BaseModel):
    """Payload to preview an import using a specified or corrected column mapping."""

    model_config = ConfigDict(extra="ignore")

    mapping: ColumnMapping | dict[str, Any]


class ImportPreviewResponse(BaseModel):
    """Preview of what will be imported based on column mapping."""

    job_id: str
    entity_type: str
    mapping: dict[str, Any] = Field(default_factory=dict)
    total_rows: int
    created_estimate: int
    updated_estimate: int
    samples: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    rejected: list[dict[str, Any]] = Field(default_factory=list)


class ImportConfirmResponse(BaseModel):
    """Confirmation outcome after writing spreadsheet rows to the database."""

    job_id: str
    created: int
    updated: int
    rejected: int
    tagged: int
    warnings: list[str] = Field(default_factory=list)
    rejected_samples: list[dict[str, Any]] = Field(default_factory=list)
    searchable: bool


class ImportJobResponse(BaseModel):
    """Status and summary of an ingestion job."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    source_type: str
    filename: str | None = None
    status: str
    entity_type: str | None = None
    total_rows: int | None = None
    processed_rows: int | None = None
    created_rows: int | None = None
    updated_rows: int | None = None
    rejected_rows: int | None = None
    error: str | None = None
    created_at: datetime
