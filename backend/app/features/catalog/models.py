"""Catalog and Ingestion Database Models.

This module encapsulates all database entities related to the product and service
catalog for tenants, including tags, catalog items, and spreadsheet ingestion jobs.

Entities:
---------
1. CatalogItem:
   - The core item sold or offered by a business (e.g. hotel room, tour, product, medical service).
   - Contains names, pricing, availability state, contact info, and media.
   - Generates and stores `search_text` which is embedded into the vector store.
2. Tag:
   - Organizational labels for catalog items (e.g. "beachfront", "family-friendly").
   - Can store multi-lingual synonyms to enhance natural language search retrieval.
3. CatalogItemTag:
   - Many-to-many junction table connecting CatalogItem to Tag.
4. IngestionJob:
   - Tracks file upload imports (CSV, Excel).
   - Stores mapping proposals, progress counters, and error states.
5. IngestionRow:
   - Staged individual rows before final user confirmation into the catalog.
"""

from __future__ import annotations

from app.models.catalog import (
    CatalogItem,
    CatalogItemTag,
    Tag,
)
from app.models.ingestion import (
    IngestionJob,
    IngestionRow,
)

__all__ = [
    "CatalogItem",
    "CatalogItemTag",
    "IngestionJob",
    "IngestionRow",
    "Tag",
]
