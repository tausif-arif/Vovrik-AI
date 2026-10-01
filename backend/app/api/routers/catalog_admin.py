"""Catalog and outcomes administration.

These routes exist because a client cannot configure their agent without them. The
dashboard already had reads for conversations, knowledge, traces and usage; what was
missing was the write side — the catalog items the agent searches, the allowed origins
the widget is permitted to run on, and the leads that fall out of a conversation.

Every route runs on `admin_session`, which sets `app.tenant_id` for the transaction,
so RLS filters each query whether or not it repeats `tenant_id` in the WHERE clause.
The explicit filters are kept anyway: they make the code readable without knowing RLS,
and they keep the SQL valid if a query is ever run outside the tenant scope.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app.api.deps import admin_session_dep as admin_session
from app.api.deps import claims_dep
from app.db.rls import set_tenant
from app.errors import NotFound, ValidationFailed
from app.models.audit import AuditLog
from app.models.catalog import CatalogItem, CatalogItemTag, Tag
from app.models.outcomes import Feedback, Lead, LeadEvent
from app.models.tenant import TenantDomain
from app.services.tenants import normalise_origin

router = APIRouter(prefix="/v1/admin", tags=["admin"])

# Same rationale as the dashboard list cap: one consumer, a constant is not a breaking
# change later, and an unbounded list is how a dashboard endpoint times out.
LIST_LIMIT = 100

SLUG_STRIP = re.compile(r"[^a-z0-9]+")


# --------------------------------------------------------------------------------------
# Domains: the widget's origin allowlist
# --------------------------------------------------------------------------------------


class DomainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    origin: str = Field(min_length=4, max_length=255)
    is_widget_origin: bool = True
    is_admin_origin: bool = False


class DomainOut(BaseModel):
    id: str
    origin: str
    is_widget_origin: bool
    is_admin_origin: bool
    created_at: datetime


def _domain_out(row: TenantDomain) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "origin": row.origin,
        "is_widget_origin": row.is_widget_origin,
        "is_admin_origin": row.is_admin_origin,
        "created_at": row.created_at,
    }


@router.get("/domains")
async def list_domains(session: admin_session) -> list[dict[str, Any]]:
    rows = (
        await session.execute(select(TenantDomain).order_by(TenantDomain.created_at.desc()))
    ).scalars().all()
    return [_domain_out(r) for r in rows]


@router.post("/domains", status_code=201)
async def add_domain(payload: DomainRequest, session: admin_session, claims: claims_dep) -> dict:
    """Allowlist an origin the widget may be served from.

    Normalised before storage so `https://Shop.Example.com/` and
    `https://shop.example.com` cannot both be inserted and then disagree at match
    time. Re-adding an existing origin updates its flags instead of failing: the
    client's intent is "this origin is allowed, as a widget origin", and a unique
    violation would express that as an error they cannot act on.
    """
    origin = normalise_origin(payload.origin)
    if not origin:
        raise ValidationFailed("That does not look like a valid origin.", extra={"field": "origin"})

    existing = (
        await session.execute(select(TenantDomain).where(TenantDomain.origin == origin))
    ).scalar_one_or_none()
    if existing is not None:
        existing.is_widget_origin = existing.is_widget_origin or payload.is_widget_origin
        existing.is_admin_origin = existing.is_admin_origin or payload.is_admin_origin
        await session.commit()
        await set_tenant(session, str(claims.tenant_id))
        return _domain_out(existing)

    row = TenantDomain(
        origin=origin,
        is_widget_origin=payload.is_widget_origin,
        is_admin_origin=payload.is_admin_origin,
    )
    session.add(row)
    session.add(
        AuditLog(
            tenant_id=claims.tenant_id,
            actor_user_id=claims.user_id,
            action="domain.added",
            target_type="tenant_domain",
            target_id=str(row.id),
            after={"origin": origin},
        )
    )
    await session.commit()
    await set_tenant(session, str(claims.tenant_id))
    return _domain_out(row)


@router.delete("/domains/{domain_id}", status_code=204)
async def remove_domain(domain_id: uuid.UUID, session: admin_session, claims: claims_dep) -> None:
    """Remove an origin.

    Revoking the last widget origin locks the client out of their own site, so the
    deletion is allowed but the response is still 204: the dashboard re-reads the list
    and the UI disables the widget key when nothing is left. Blocking the request here
    would leave a client who deliberately turned the widget off unable to do it.
    """
    row = (
        await session.execute(select(TenantDomain).where(TenantDomain.id == domain_id))
    ).scalar_one_or_none()
    if row is None:
        raise NotFound("domain", str(domain_id))
    session.add(
        AuditLog(
            tenant_id=claims.tenant_id,
            actor_user_id=claims.user_id,
            action="domain.removed",
            target_type="tenant_domain",
            target_id=str(row.id),
            before={"origin": row.origin},
        )
    )
    await session.delete(row)
    await session.commit()


# --------------------------------------------------------------------------------------
# Catalog
# --------------------------------------------------------------------------------------


class CatalogItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_type: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    slug: str | None = Field(default=None, max_length=255)
    headline: str | None = Field(default=None, max_length=512)
    description: str | None = Field(default=None, max_length=20_000)
    attributes: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list, max_length=40)
    price_state: Literal["live", "on_request", "unknown", "stale"] = "unknown"
    price_min: float | None = Field(default=None, ge=0)
    price_max: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=3)
    availability_state: Literal["available", "limited", "unavailable", "unknown"] = "unknown"
    contact: dict[str, Any] = Field(default_factory=dict)
    location: dict[str, Any] = Field(default_factory=dict)
    media: list[dict[str, Any]] = Field(default_factory=list, max_length=12)
    status: Literal["active", "draft", "archived"] = "active"
    is_published: bool = True


def _slugify(name: str) -> str:
    slug = SLUG_STRIP.sub("-", name.strip().lower()).strip("-")
    return slug[:240] or "item"


def _item_out(row: CatalogItem, tags: list[str]) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "entity_type": row.entity_type,
        "slug": row.slug,
        "name": row.name,
        "headline": row.headline,
        "description": row.description,
        "attributes": row.attributes or {},
        "tags": tags,
        "price_state": row.price_state,
        "price_min": float(row.price_min) if row.price_min is not None else None,
        "price_max": float(row.price_max) if row.price_max is not None else None,
        "currency": row.currency,
        "availability_state": row.availability_state,
        "contact": row.contact or {},
        "location": row.location or {},
        "media": row.media or [],
        "status": row.status,
        "is_published": row.is_published,
        "embedding_state": row.embedding_state,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def _decimal(value: float | None) -> Decimal | None:
    return None if value is None else Decimal(str(value))


async def _unique_slug(session, tenant_id: uuid.UUID, base: str, exclude: uuid.UUID | None) -> str:
    """Find a slug that is free for this tenant.

    `(tenant_id, slug)` is unique in Postgres, so a duplicate raises at flush time with
    a constraint name rather than anything a client can act on. Checked here instead.
    """
    candidate = base
    for _ in range(50):
        query = select(CatalogItem.id).where(
            CatalogItem.slug == candidate,
        )
        if exclude is not None:
            query = query.where(CatalogItem.id != exclude)
        if (await session.execute(query)).first() is None:
            return candidate
        candidate = f"{base[:235]}-{uuid.uuid4().hex[:6]}"
    raise ValidationFailed(
            "Could not derive a unique slug for this name.", extra={"field": "slug"}
        )


def build_search_text(row: CatalogItem, tag_names: list[str]) -> str:
    """The text that gets embedded.

    Mirrors the import path's builder on purpose: items created in the dashboard and
    items created from a CSV must embed the same shape, otherwise retrieval quality
    silently depends on how the client happened to add their data.
    """
    parts = [
        row.name,
        row.headline or "",
        row.description or "",
        " ".join(tag_names),
    ]
    attribute_bits = [f"{k} {v}" for k, v in (row.attributes or {}).items() if isinstance(v, str)]
    parts.extend(attribute_bits)
    return " ".join(p for p in parts if p).strip()[:8000]


async def _sync_tags(
    session, tenant_id: uuid.UUID, item: CatalogItem, names: list[str]
) -> list[str]:
    """Attach tags by name, creating missing ones.

    Idempotent per tenant: `tag` is unique on `(tenant_id, slug)`, so an existing tag is
    reused rather than duplicated on every edit.
    """
    clean: list[str] = []
    for raw in names:
        name = raw.strip()
        if not name:
            continue
        slug = _slugify(name)[:128]
        tag = (
            await session.execute(
                select(Tag).where(Tag.tenant_id == tenant_id, Tag.slug == slug)
            )
        ).scalar_one_or_none()
        if tag is None:
            tag = Tag(name=name, slug=slug)
            session.add(tag)
            await session.flush()
        link = (
            await session.execute(
                select(CatalogItemTag).where(
                    CatalogItemTag.tenant_id == tenant_id, CatalogItemTag.tag_id == tag.id
                )
            )
        ).scalar_one_or_none()
        if link is None:
            session.add(CatalogItemTag(tag_id=tag.id))
        clean.append(name)
    return clean


async def _tags_for(session, tenant_id: uuid.UUID, item_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    """Names for many items in two queries.

    The dashboard lists 100 items; a per-item tag query would be 100 round trips on
    every page load.
    """
    if not item_ids:
        return {}
    rows = (
        await session.execute(
            select(CatalogItemTag.item_id, Tag.name)
            .join(Tag, Tag.id == CatalogItemTag.tag_id)
            .where(CatalogItemTag.tenant_id == tenant_id, CatalogItemTag.item_id.in_(item_ids))
            .order_by(Tag.name)
        )
    ).all()
    out: dict[uuid.UUID, list[str]] = {i: [] for i in item_ids}
    for item_id, name in rows:
        out[item_id].append(name)
    return out


@router.get("/catalog")
async def list_catalog(
    session: admin_session,
    entity_type: str | None = Query(default=None, max_length=64),
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=LIST_LIMIT, ge=1, le=500),
) -> list[dict[str, Any]]:
    query = select(CatalogItem)
    if entity_type:
        query = query.where(CatalogItem.entity_type == entity_type)
    if q:
        # ilike rather than full-text: the dashboard is a browser-side search box over a
        # few hundred rows, and a tsquery would reject the half-typed words that box
        # is full of.
        query = query.where(CatalogItem.name.ilike(f"%{q.strip()}%"))
    rows = (
        await session.execute(query.order_by(CatalogItem.updated_at.desc()).limit(limit))
    ).scalars().all()
    tags = await _tags_for(session, rows[0].tenant_id if rows else uuid.UUID(int=0), [r.id for r in rows])
    return [_item_out(r, tags.get(r.id, [])) for r in rows]


@router.get("/catalog/stats")
async def catalog_stats(session: admin_session) -> dict[str, Any]:
    """Counts per entity type, plus published/total, for the dashboard header."""
    rows = (
        await session.execute(
            select(CatalogItem.entity_type, func.count(CatalogItem.id)).group_by(
                CatalogItem.entity_type
            )
        )
    ).all()
    total = int(sum(count for _, count in rows))
    published = int(
        (
            await session.execute(
                select(func.count(CatalogItem.id)).where(CatalogItem.is_published.is_(True))
            )
        ).scalar_one()
    )
    by_type = {entity_type: int(count) for entity_type, count in rows}
    return {"total": total, "published": published, "by_entity_type": by_type}


@router.post("/catalog", status_code=201)
async def create_catalog_item(
    payload: CatalogItemRequest, session: admin_session, claims: claims_dep
) -> dict[str, Any]:
    """Create an item and index it for retrieval.

    `search_text` is built here rather than left to the embedding pipeline, because
    Postgres lexical search reads the same column and would otherwise match nothing for
    an item added by hand.
    """
    if (
        payload.price_min is not None
        and payload.price_max is not None
        and payload.price_max < payload.price_min
    ):
        raise ValidationFailed(
            "Maximum price cannot be below the minimum.", extra={"field": "price_max"}
        )

    item = CatalogItem(
        entity_type=payload.entity_type,
        name=payload.name,
        slug=_slugify(payload.slug or payload.name),
        headline=payload.headline,
        description=payload.description,
        attributes=payload.attributes,
        price_state=payload.price_state,
        price_min=_decimal(payload.price_min),
        price_max=_decimal(payload.price_max),
        currency=payload.currency,
        price_as_of=datetime.now(UTC) if payload.price_state == "live" else None,
        availability_state=payload.availability_state,
        contact=payload.contact,
        location=payload.location,
        media=payload.media,
        status=payload.status,
        is_published=payload.is_published,
        embedding_state="pending",
    )
    session.add(item)
    await session.flush()
    item.slug = await _unique_slug(session, claims.tenant_id, item.slug, None)
    tag_names = await _sync_tags(session, claims.tenant_id, item, payload.tags)
    item.search_text = build_search_text(item, tag_names)
    session.add(
        AuditLog(
            tenant_id=claims.tenant_id,
            actor_user_id=claims.user_id,
            action="catalog.created",
            target_type="catalog_item",
            target_id=str(item.id),
            after={"name": item.name, "entity_type": item.entity_type},
        )
    )
    await session.commit()
    await set_tenant(session, str(claims.tenant_id))
    return _item_out(item, tag_names)


@router.put("/catalog/{item_id}")
async def update_catalog_item(
    item_id: uuid.UUID,
    payload: CatalogItemRequest,
    session: admin_session,
    claims: claims_dep,
) -> dict[str, Any]:
    """Replace an item's editable fields.

    Full replace rather than a merge: the dashboard form submits the whole item, so a
    partial update would make removing a field impossible. Anything the form does not
    own (embedding state, created_at) is left alone.
    """
    item = (
        await session.execute(select(CatalogItem).where(CatalogItem.id == item_id))
    ).scalar_one_or_none()
    if item is None:
        raise NotFound("catalog item", str(item_id))

    if (
        payload.price_min is not None
        and payload.price_max is not None
        and payload.price_max < payload.price_min
    ):
        raise ValidationFailed(
            "Maximum price cannot be below the minimum.", extra={"field": "price_max"}
        )

    previous_name = item.name
    item.entity_type = payload.entity_type
    item.name = payload.name
    if payload.slug:
        item.slug = _slugify(payload.slug)
    item.headline = payload.headline
    item.description = payload.description
    item.attributes = payload.attributes
    item.price_state = payload.price_state
    item.price_min = _decimal(payload.price_min)
    item.price_max = _decimal(payload.price_max)
    item.currency = payload.currency
    item.price_as_of = datetime.now(UTC) if payload.price_state == "live" else None
    item.availability_state = payload.availability_state
    item.contact = payload.contact
    item.location = payload.location
    item.media = payload.media
    item.status = payload.status
    item.is_published = payload.is_published
    # Content changed, so whatever is in the vector index is now wrong. Marked stale
    # rather than silently left indexed: retrieval must not serve a description the
    # client has already replaced.
    item.embedding_state = "pending"

    tag_names = await _sync_tags(session, claims.tenant_id, item, payload.tags)
    item.search_text = build_search_text(item, tag_names)
    session.add(
        AuditLog(
            tenant_id=claims.tenant_id,
            actor_user_id=claims.user_id,
            action="catalog.updated",
            target_type="catalog_item",
            target_id=str(item.id),
            before={"name": previous_name},
            after={"name": item.name},
        )
    )
    await session.commit()
    await set_tenant(session, str(claims.tenant_id))
    return _item_out(item, tag_names)


@router.delete("/catalog/{item_id}", status_code=204)
async def delete_catalog_item(
    item_id: uuid.UUID, session: admin_session, claims: claims_dep
) -> None:
    """Archive rather than delete.

    A client who removes a listing still has conversations referencing it, and a hard
    delete would leave those transcripts quoting an item that no longer exists with no
    trace of why. Archiving also keeps the row out of search (`is_published`).
    """
    item = (
        await session.execute(select(CatalogItem).where(CatalogItem.id == item_id))
    ).scalar_one_or_none()
    if item is None:
        raise NotFound("catalog item", str(item_id))
    item.status = "archived"
    item.is_published = False
    session.add(
        AuditLog(
            tenant_id=claims.tenant_id,
            actor_user_id=claims.user_id,
            action="catalog.archived",
            target_type="catalog_item",
            target_id=str(item.id),
            before={"name": item.name, "status": "active"},
        )
    )
    await session.commit()


@router.get("/tags")
async def list_tags(session: admin_session, limit: int = Query(default=200, ge=1, le=1000)) -> list[dict]:
    rows = (
        await session.execute(select(Tag).order_by(Tag.name).limit(limit))
    ).scalars().all()
    return [
        {"id": str(t.id), "name": t.name, "slug": t.slug, "entity_type": t.entity_type}
        for t in rows
    ]


# --------------------------------------------------------------------------------------
# Leads and feedback
# --------------------------------------------------------------------------------------


@router.get("/leads")
async def list_leads(
    session: admin_session, limit: int = Query(default=LIST_LIMIT, ge=1, le=500)
) -> list[dict[str, Any]]:
    rows = (
        await session.execute(select(Lead).order_by(Lead.created_at.desc()).limit(limit))
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "lead_type": r.lead_type,
            "status": r.status,
            "contact_name": r.contact_name,
            "contact_phone": r.contact_phone,
            "contact_email": r.contact_email,
            "notes": r.notes,
            "payload": r.payload or {},
            "conversation_id": str(r.conversation_id) if r.conversation_id else None,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/leads/{lead_id}/forward", status_code=204)
async def mark_lead_forwarded(
    lead_id: uuid.UUID, session: admin_session, claims: claims_dep
) -> None:
    """Record that a lead reached the business.

    The forwarding itself happens on the visitor's side (a WhatsApp deep link the
    client taps), so the API cannot observe it. This is the client's explicit
    confirmation, which is why it is a separate action rather than an automatic
    transition on creation.
    """
    lead = (
        await session.execute(select(Lead).where(Lead.id == lead_id))
    ).scalar_one_or_none()
    if lead is None:
        raise NotFound("lead", str(lead_id))
    lead.status = "forwarded"
    lead.forwarded_at = datetime.now(UTC)
    session.add(
        LeadEvent(
            lead_id=lead.id,
            event_type="forwarded",
            source="admin",
            meta={"by": str(claims.user_id)},
        )
    )
    await session.commit()


@router.get("/feedback")
async def list_feedback(
    session: admin_session,
    review_status: str | None = Query(default=None, max_length=24),
    limit: int = Query(default=LIST_LIMIT, ge=1, le=500),
) -> list[dict[str, Any]]:
    """Feedback, worst first.

    Ordered by rating ascending then newest: the review queue's job is to surface the
    answers that went badly, and ordering by recency first would bury a 1-star answer
    from last week under today's 5-star answers.
    """
    query = select(Feedback)
    if review_status:
        query = query.where(Feedback.review_status == review_status)
    rows = (
        await session.execute(
            query.order_by(Feedback.rating.asc().nullslast(), Feedback.created_at.desc()).limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "rating": r.rating,
            "tags": list(r.tags or []),
            "comment": r.comment,
            "trigger": r.trigger,
            "review_status": r.review_status,
            "conversation_id": str(r.conversation_id) if r.conversation_id else None,
            "trace_id": str(r.trace_id) if r.trace_id else None,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/feedback/{feedback_id}/review", status_code=204)
async def review_feedback(
    feedback_id: uuid.UUID,
    session: admin_session,
    claims: claims_dep,
    review_status: str = Query(default="reviewed", pattern="^(reviewed|dismissed|none)$"),
    note: str | None = Query(default=None, max_length=2000),
) -> None:
    """Mark feedback as handled.

    There is deliberately no endpoint that changes a prompt from a rating. Ratings
    produce review-queue items and eval cases; a human decides, and the eval run proves
    the change (app.md L72).
    """
    row = (
        await session.execute(select(Feedback).where(Feedback.id == feedback_id))
    ).scalar_one_or_none()
    if row is None:
        raise NotFound("feedback", str(feedback_id))
    row.review_status = review_status
    row.reviewed_by = claims.user_id
    row.reviewed_at = datetime.now(UTC)
    if note:
        row.review_note = note
    await session.commit()


__all__ = ["router"]
