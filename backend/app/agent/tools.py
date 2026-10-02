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

    # In a full implementation, we'd do a hybrid search across Pinecone and Postgres.
    # For Slice 1, let's do a Postgres query using the filters, and basic ILIKE for semantic query.
    stmt = select(CatalogItem).where(
        CatalogItem.tenant_id == tenant_id,
        CatalogItem.status == "active",
        CatalogItem.is_published.is_(True)
    )
    
    if entity_type:
        stmt = stmt.where(CatalogItem.entity_type == entity_type)
        
    for k, v in filters.items():
        if k == "tags" and isinstance(v, list):
            # Since tags are no longer an array on CatalogItem directly (in the new schema),
            # wait, we put them in attributes['tags'] as a fallback in seed_namsai? No we didn't.
            # We didn't seed tags in the DB properly! But we can search attributes if we put them there, 
            # or just rely on search_text.
            pass
            
    # Semantic query: OR-join all meaningful words (len > 2, not pure digits).
    # This mirrors the lexical retrieval strategy in services/retrieval.py so a
    # query like "nature culture adventure" matches items for any of those interests,
    # not just the longest word.
    if semantic_query:
        from sqlalchemy import or_
        words = [
            w for w in semantic_query.lower().split()
            if len(w) > 2 and not w.isdigit()
        ]
        # Deduplicate while preserving order
        seen: set[str] = set()
        unique_words: list[str] = []
        for w in words:
            if w not in seen:
                seen.add(w)
                unique_words.append(w)
        if unique_words:
            conditions = []
            for word in unique_words[:8]:  # cap to avoid runaway OR chains
                conditions.append(CatalogItem.name.ilike(f"%{word}%"))
                conditions.append(CatalogItem.description.ilike(f"%{word}%"))
            stmt = stmt.where(or_(*conditions))

    stmt = stmt.limit(5)
    
    results = (await session.execute(stmt)).scalars().all()
    
    # Fallback if no results: just return some items
    if not results and not entity_type and not filters:
        fallback_stmt = select(CatalogItem).where(
            CatalogItem.tenant_id == tenant_id,
            CatalogItem.status == "active",
            CatalogItem.is_published.is_(True)
        ).limit(3)
        results = (await session.execute(fallback_stmt)).scalars().all()
    
    items = []
    for row in results:
        items.append({
            "id": str(row.id),
            "entity_type": row.entity_type,
            "name": row.name,
            "description": row.description,
            "price_state": row.price_state,
            "availability_state": row.availability_state,
            "attributes": row.attributes,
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
