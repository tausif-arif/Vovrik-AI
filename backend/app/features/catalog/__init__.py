"""Catalog feature module.

Encapsulates catalog items, tags, and spreadsheet ingestion.
"""

from app.features.catalog.models import (
    CatalogItem,
    CatalogItemTag,
    IngestionJob,
    IngestionRow,
    Tag,
)
from app.features.catalog.repository import CatalogRepository
from app.features.catalog.routes import router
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

__all__ = [
    "CatalogItem",
    "CatalogItemCreate",
    "CatalogItemResponse",
    "CatalogItemTag",
    "CatalogItemUpdate",
    "CatalogRepository",
    "CatalogService",
    "ImportConfirmResponse",
    "ImportJobResponse",
    "ImportPreviewRequest",
    "ImportPreviewResponse",
    "ImportUploadResponse",
    "IngestionJob",
    "IngestionRow",
    "Tag",
    "TagCreate",
    "TagResponse",
    "router",
]
