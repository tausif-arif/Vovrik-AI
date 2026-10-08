"""Outcomes administration (Leads and Feedback).

NOTE:
- Domains and origin management have been moved to `app.features.tenants`.
- Catalog and spreadsheet ingestion have been moved to `app.features.catalog`.
- The routes below handle lead forwarding and user feedback reviews.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import admin_session_dep as admin_session
from app.api.deps import claims_dep
from app.errors import NotFound
from app.models.outcomes import Feedback, Lead, LeadEvent

router = APIRouter(prefix="/v1/admin", tags=["admin"])

LIST_LIMIT = 100


# --------------------------------------------------------------------------------------
# Leads
# --------------------------------------------------------------------------------------

@router.get("/leads")
async def list_leads(
    session: admin_session, limit: int = Query(default=LIST_LIMIT, ge=1, le=500)
) -> list[dict[str, Any]]:
    """Fetch captured visitor leads for the authenticated tenant."""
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
    """Record that a lead reached the business owner/staff."""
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


# --------------------------------------------------------------------------------------
# Feedback
# --------------------------------------------------------------------------------------

@router.get("/feedback")
async def list_feedback(
    session: admin_session,
    review_status: str | None = Query(default=None, max_length=24),
    limit: int = Query(default=LIST_LIMIT, ge=1, le=500),
) -> list[dict[str, Any]]:
    """List visitor feedback reviews, ordered by worst rating first."""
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
    """Mark feedback review queue item as handled or dismissed."""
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
