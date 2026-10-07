from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import tool
from langchain_core.runnables.config import RunnableConfig
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import CatalogItem
from app.services import retrieval

async def search_catalog(
    entity_type: str | None, 
    filters: dict[str, Any], 
    semantic_query: str,
    config: RunnableConfig,
) -> list[dict[str, Any]]:
    """Search the tenant's catalog of items.
    
    Args:
        entity_type: Optional. The type of entity being searched.
        filters: Exact filters to apply.
        semantic_query: Natural language query to match against the item description.
    """
    session: AsyncSession = config["configurable"]["session"]
    tenant_id: str = config["configurable"]["tenant_id"]
    embeddings = config["configurable"]["embeddings"]
    vectors = config["configurable"]["vectors"]

    from sqlalchemy import or_
    import re

    clean_q = (semantic_query or "").strip()
    clean_q = re.sub(
        r'^(tell\s+me\s+more\s+about|tell\s+me\s+about|what\s+is|what\s+are|details\s+about|explain|tell\s+about)\s+',
        '',
        clean_q,
        flags=re.IGNORECASE,
    ).strip() or clean_q

    async def _run_query(filter_type: bool):
        stmt = select(CatalogItem).where(
            CatalogItem.tenant_id == tenant_id,
            CatalogItem.status == "active",
            CatalogItem.is_published.is_(True)
        )
        if filter_type and entity_type:
            stmt = stmt.where(CatalogItem.entity_type.ilike(f"%{entity_type}%"))

        if clean_q:
            tokens = [
                tok.strip(".,;:?!'\"()[]{}")
                for tok in clean_q.lower().split()
                if len(tok.strip(".,;:?!'\"()[]{}")) >= 2
            ]
            seen: set[str] = set()
            meaningful_tokens: list[str] = []
            for tok in tokens:
                if tok not in seen and tok not in ("about", "more", "tell", "this", "that", "with", "from", "for"):
                    seen.add(tok)
                    meaningful_tokens.append(tok)

            conditions = []
            if len(clean_q) >= 3:
                conditions.append(CatalogItem.name.ilike(f"%{clean_q}%"))
                conditions.append(CatalogItem.search_text.ilike(f"%{clean_q}%"))
            for tok in meaningful_tokens[:8]:
                conditions.append(CatalogItem.name.ilike(f"%{tok}%"))
                conditions.append(CatalogItem.description.ilike(f"%{tok}%"))
                conditions.append(CatalogItem.search_text.ilike(f"%{tok}%"))

            if conditions:
                stmt = stmt.where(or_(*conditions))

        stmt = stmt.limit(5)
        return (await session.execute(stmt)).scalars().all()

    results = await _run_query(filter_type=True)
    if not results and entity_type:
        results = await _run_query(filter_type=False)

    items = []
    for row in results:
        img = None
        if row.media and isinstance(row.media, list) and len(row.media) > 0 and isinstance(row.media[0], dict):
            img = row.media[0].get("url")
        elif isinstance(row.attributes, dict):
            img = row.attributes.get("image_url") or row.attributes.get("image")

        items.append({
            "id": str(row.id),
            "entity_type": row.entity_type,
            "name": row.name,
            "description": row.description,
            "image_url": img,
            "price_state": row.price_state,
            "price_min": float(row.price_min) if row.price_min else None,
            "currency": row.currency,
            "availability_state": row.availability_state,
            "attributes": row.attributes or {},
        })
    return items

async def get_item(item_id: str, config: RunnableConfig) -> dict[str, Any]:
    """Get the full details of a specific catalog item by its ID."""
    session: AsyncSession = config["configurable"]["session"]
    tenant_id: str = config["configurable"]["tenant_id"]
    
    row = (await session.execute(
        select(CatalogItem).where(
            CatalogItem.tenant_id == tenant_id,
            CatalogItem.id == item_id
        )
    )).scalar_one_or_none()
    
    if not row:
        return {"error": "Item not found"}
        
    return {
        "id": str(row.id),
        "entity_type": row.entity_type,
        "name": row.name,
        "description": row.description,
        "price_state": row.price_state,
        "availability_state": row.availability_state,
        "attributes": row.attributes,
    }

async def search_knowledge(query: str, config: RunnableConfig) -> str:
    """Search the tenant's knowledge documents (FAQs, articles, rules)."""
    session: AsyncSession = config["configurable"]["session"]
    tenant_id: str = config["configurable"]["tenant_id"]
    embeddings = config["configurable"]["embeddings"]
    vectors = config["configurable"]["vectors"]
    
    passages = await retrieval.search(
        session,
        query,
        tenant_id=tenant_id,
        embeddings=embeddings,
        vectors=vectors,
    )
    
    if not passages:
        return "No relevant knowledge found."
        
    return retrieval.as_context(passages)

async def get_contact(item_id: str | None, config: RunnableConfig) -> dict[str, Any]:
    """Get contact information (like a WhatsApp link)."""
    tenant_config: dict[str, Any] = config["configurable"]["tenant_config"]
    
    # In a real app we might fetch item-specific contact.
    # For now, fallback to tenant actions
    actions = tenant_config.get("actions", [])
    whatsapp = next((a for a in actions if a["id"] == "whatsapp"), None)
    
    return {
        "contact_action": whatsapp or {"kind": "phone", "value": "+91-0000000000", "label": "Call us"}
    }

async def check_availability(item_id: str, dates: str, config: RunnableConfig) -> str:
    """Check if an item is available on the given dates."""
    session: AsyncSession = config["configurable"]["session"]
    tenant_id: str = config["configurable"]["tenant_id"]
    
    row = (await session.execute(
        select(CatalogItem).where(
            CatalogItem.tenant_id == tenant_id,
            CatalogItem.id == item_id
        )
    )).scalar_one_or_none()
    
    if not row:
        return "Item not found"
        
    # As per Slice 1 spec: returns "unknown" if no live data
    if row.availability_state in ("unknown", None):
        return "Availability is unknown for these dates. Please contact us to confirm."
        
    return f"Item is {row.availability_state}."
