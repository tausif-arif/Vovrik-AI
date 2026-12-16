from __future__ import annotations

import re
import uuid
from typing import Any

from langchain_core.runnables.config import RunnableConfig
from sqlalchemy import String, cast, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import CatalogItem, CatalogItemTag, Tag
from app.services import retrieval

_NOISE_WORDS = frozenset(
    {"about", "more", "tell", "this", "that", "with", "from", "for", "near", "nearby", "around", "find", "show"}
)


def _format_catalog_row(row: CatalogItem) -> dict[str, Any]:
    img = None
    if row.media and isinstance(row.media, list) and len(row.media) > 0:
        first = row.media[0]
        if isinstance(first, dict):
            img = first.get("url")
        elif isinstance(first, str):
            img = first
    elif isinstance(row.attributes, dict):
        img = row.attributes.get("image_url") or row.attributes.get("image")

    return {
        "id": str(row.id),
        "entity_type": row.entity_type,
        "name": row.name,
        "headline": row.headline,
        "description": row.description,
        "image_url": img,
        "price_state": row.price_state,
        "price_min": float(row.price_min) if row.price_min else None,
        "price_max": float(row.price_max) if row.price_max else None,
        "currency": row.currency,
        "availability_state": row.availability_state,
        "location": row.location or {},
        "contact": row.contact or {},
        "attributes": row.attributes or {},
    }


async def search_catalog(
    entity_type: str | None,
    filters: dict[str, Any],
    semantic_query: str,
    config: RunnableConfig,
) -> list[dict[str, Any]]:
    """Hybrid search over the tenant's catalog: structured Postgres filters + Pinecone semantics."""
    session: AsyncSession = config["configurable"]["session"]
    tenant_id: str = config["configurable"]["tenant_id"]
    embeddings = config["configurable"].get("embeddings")
    vectors = config["configurable"].get("vectors")

    clean_q = (semantic_query or "").strip()
    clean_q = re.sub(
        r"^(tell\s+me\s+more\s+about|tell\s+me\s+about|what\s+is|what\s+are|details\s+about|explain|tell\s+about)\s+",
        "",
        clean_q,
        flags=re.IGNORECASE,
    ).strip() or clean_q

    flt = filters if isinstance(filters, dict) else {}
    max_price = flt.get("max_price") or flt.get("budget") or flt.get("price_max")
    landmark_filter = flt.get("landmark") or flt.get("near_landmark") or flt.get("location")
    tag_filter = flt.get("tags")
    if isinstance(tag_filter, str):
        tag_filter = [tag_filter]

    def _base_stmt(use_entity_type: bool, use_filters: bool):
        stmt = select(CatalogItem).where(
            CatalogItem.tenant_id == tenant_id,
            CatalogItem.status == "active",
            CatalogItem.is_published.is_(True),
        )
        if use_entity_type and entity_type:
            stmt = stmt.where(CatalogItem.entity_type.ilike(f"%{entity_type}%"))
        if use_filters:
            if max_price is not None:
                try:
                    stmt = stmt.where(
                        or_(
                            CatalogItem.price_min.is_(None),
                            CatalogItem.price_min <= float(max_price),
                        )
                    )
                except (TypeError, ValueError):
                    pass
            if landmark_filter and isinstance(landmark_filter, str):
                stmt = stmt.where(
                    or_(
                        cast(CatalogItem.location, String).ilike(f"%{landmark_filter}%"),
                        CatalogItem.search_text.ilike(f"%{landmark_filter}%"),
                    )
                )
            if tag_filter and isinstance(tag_filter, list):
                clean_tags = [str(t).strip().lower() for t in tag_filter if str(t).strip()]
                if clean_tags:
                    stmt = stmt.where(
                        CatalogItem.id.in_(
                            select(CatalogItemTag.item_id)
                            .join(Tag, Tag.id == CatalogItemTag.tag_id)
                            .where(
                                CatalogItemTag.tenant_id == tenant_id,
                                or_(
                                    Tag.slug.in_(clean_tags),
                                    Tag.name.in_(clean_tags),
                                ),
                            )
                        )
                    )
        return stmt

    # 1. Semantic recall via Pinecone (when configured)
    vector_rows: dict[str, tuple[CatalogItem, float]] = {}
    if embeddings is not None and vectors is not None and clean_q:
        try:
            embedded = await embeddings.embed([clean_q], input_type="query")
            hits = await vectors.query_catalog(
                embedded[0].vector,
                tenant_id,
                entity_type=entity_type,
                top_k=12,
            )
            if not hits and entity_type:
                hits = await vectors.query_catalog(embedded[0].vector, tenant_id, top_k=12)
            strong_hits = [h for h in hits if h.score >= 0.25]
            hit_uuids: list[uuid.UUID] = []
            score_map: dict[str, float] = {}
            for h in strong_hits:
                try:
                    hit_uuids.append(uuid.UUID(h.item_id))
                    score_map[h.item_id] = h.score
                except (ValueError, TypeError):
                    continue
            if hit_uuids:
                stmt = _base_stmt(use_entity_type=False, use_filters=True).where(
                    CatalogItem.id.in_(hit_uuids)
                )
                matched = (await session.execute(stmt)).scalars().all()
                for row in matched:
                    vector_rows[str(row.id)] = (row, score_map.get(str(row.id), 0.0))
        except Exception:
            pass

    # 2. Structured + Lexical Postgres query (always runs as authority + fallback)
    async def _run_lexical(use_entity_type: bool, use_filters: bool) -> list[CatalogItem]:
        stmt = _base_stmt(use_entity_type=use_entity_type, use_filters=use_filters)
        if clean_q:
            tokens = [
                tok.strip(".,;:?!'\"()[]{}")
                for tok in clean_q.lower().split()
                if len(tok.strip(".,;:?!'\"()[]{}")) >= 2
            ]
            seen: set[str] = set()
            meaningful_tokens: list[str] = []
            for tok in tokens:
                if tok not in seen and tok not in _NOISE_WORDS:
                    seen.add(tok)
                    meaningful_tokens.append(tok)

            conditions = []
            if len(clean_q) >= 3:
                conditions.append(CatalogItem.name.ilike(f"%{clean_q}%"))
                conditions.append(CatalogItem.search_text.ilike(f"%{clean_q}%"))
                conditions.append(cast(CatalogItem.location, String).ilike(f"%{clean_q}%"))
            for tok in meaningful_tokens[:8]:
                conditions.append(CatalogItem.name.ilike(f"%{tok}%"))
                conditions.append(CatalogItem.headline.ilike(f"%{tok}%"))
                conditions.append(CatalogItem.description.ilike(f"%{tok}%"))
                conditions.append(CatalogItem.search_text.ilike(f"%{tok}%"))
                conditions.append(CatalogItem.entity_type.ilike(f"%{tok}%"))
                conditions.append(cast(CatalogItem.location, String).ilike(f"%{tok}%"))

            if conditions:
                stmt = stmt.where(or_(*conditions))

        stmt = stmt.limit(8)
        return list((await session.execute(stmt)).scalars().all())

    lexical_rows = await _run_lexical(use_entity_type=True, use_filters=True)
    if not lexical_rows and entity_type:
        lexical_rows = await _run_lexical(use_entity_type=False, use_filters=True)
    if not lexical_rows and flt:
        lexical_rows = await _run_lexical(use_entity_type=False, use_filters=False)

    # 3. Merge vector + lexical results (preserving semantic score order first)
    merged: list[CatalogItem] = []
    seen_ids: set[str] = set()
    for row, _score in sorted(vector_rows.values(), key=lambda pair: pair[1], reverse=True):
        sid = str(row.id)
        if sid not in seen_ids:
            seen_ids.add(sid)
            merged.append(row)
    for row in lexical_rows:
        sid = str(row.id)
        if sid not in seen_ids:
            seen_ids.add(sid)
            merged.append(row)

    return [_format_catalog_row(row) for row in merged[:5]]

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


async def capture_lead(
    *,
    name: str | None,
    phone: str | None,
    email: str | None,
    notes: str | None,
    payload: dict[str, Any] | None,
    config: RunnableConfig,
) -> dict[str, Any]:
    """Persist a real enquiry/registration Lead row only when contact details are present."""
    clean_phone = (phone or "").strip() or None
    clean_email = (email or "").strip() or None
    if not clean_phone and not clean_email:
        return {
            "lead_captured": False,
            "reason": "missing_contact",
            "message": "Need a phone number or email address before saving a request.",
        }

    session: AsyncSession = config["configurable"]["session"]
    tenant_id_str: str = config["configurable"]["tenant_id"]
    conv_id_raw: str | None = config["configurable"].get("conversation_id")

    from app.features.leads.repository import LeadRepository

    tenant_uuid = uuid.UUID(tenant_id_str)
    conv_uuid = uuid.UUID(conv_id_raw) if conv_id_raw else None
    repo = LeadRepository(session)
    lead = await repo.create_lead(
        tenant_id=tenant_uuid,
        lead_type="enquiry",
        conversation_id=conv_uuid,
        contact_name=(name or "").strip() or None,
        contact_phone=clean_phone,
        contact_email=clean_email,
        notes=(notes or "").strip() or None,
        payload=payload or {},
    )
    return {
        "lead_captured": True,
        "lead_id": str(lead.id),
        "contact_name": lead.contact_name,
        "contact_phone": lead.contact_phone,
        "contact_email": lead.contact_email,
    }
