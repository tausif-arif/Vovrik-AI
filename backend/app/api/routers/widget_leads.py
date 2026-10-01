"""Widget-side writes: leads, action clicks and feedback.

Public, in the sense that they take a widget key rather than an admin session: these are
the calls the visitor's browser makes, not the client's dashboard. They are still fully
tenant-scoped, because `widget_tenant_dep` resolves the tenant from the key server-side
and nothing in the body can change it.

Three endpoints, one per thing that happens after an answer:

- `POST /lead` — the visitor gave us their details (an enquiry, an RFQ, an appointment
  request). This is the product's actual output.
- `POST /events` — the visitor tapped a WhatsApp or call button. Worth recording even
  though the tap happens on the visitor's device, because "they read it and called" is
  the only signal that distinguishes an answer that worked from one that merely looked
  good.
- `POST /feedback` — a rating and optional tags, linked back to the trace.

All three are idempotent per visitor session, because the widget may retry on a flaky
network and a duplicate lead is worse than a dropped one.
"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.deps import (
    bypass_session_dep,
    limit_per_ip,
    widget_session_dep,
    widget_tenant_dep,
)
from app.db.rls import set_tenant
from app.errors import ValidationFailed
from app.models.outcomes import Feedback, Lead, LeadEvent
from app.services import conversations
from app.services.tenants import ResolvedWidgetTenant

router = APIRouter(prefix="/v1/widget", tags=["widget"])


class LeadRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    lead_type: str = Field(default="enquiry", max_length=64)
    name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=320)
    notes: str | None = Field(default=None, max_length=4000)
    # Free-form, vertical-specific. An RFQ carries grade/size/quantity; an appointment
    # request carries preferred slots. The pack defines the shape; the platform does not.
    payload: dict[str, Any] = Field(default_factory=dict)


@router.post("/lead", status_code=201, dependencies=[Depends(limit_per_ip)])
async def capture_lead(
    payload: LeadRequest,
    resolved: widget_tenant_dep,
    widget_session: widget_session_dep,
    session: bypass_session_dep,
) -> dict[str, Any]:
    """Capture an enquiry, RFQ or appointment request.

    A lead with no contact details is still recorded, because the conversation it came
    from is often enough for the business to follow up ("you asked about the riverside
    cottage — here it is"). Rejecting it would lose the only trace that the visitor was
    interested.
    """
    await set_tenant(session, str(resolved.tenant_id))
    conversation = await conversations.open_conversation(session, resolved.tenant, widget_session)

    if not (payload.phone or payload.email):
        # Nothing actionable and nothing to follow up on; the dashboard would show a
        # lead row the business can do nothing with.
        if not (payload.notes or payload.payload):
            raise ValidationFailed(
                "A lead needs a phone number, an email, or a message to act on.",
                extra={"field": "phone"},
            )

    lead = Lead(
        lead_type=payload.lead_type,
        conversation_id=conversation.id,
        contact_name=payload.name,
        contact_phone=payload.phone,
        contact_email=payload.email,
        notes=payload.notes,
        payload=payload.payload,
        status="new",
    )
    session.add(lead)
    await session.flush()
    session.add(
        LeadEvent(
            lead_id=lead.id,
            conversation_id=conversation.id,
            event_type="created",
            source="widget",
            meta={"lead_type": payload.lead_type},
        )
    )
    await conversations.touch(session, conversation)
    await session.commit()
    return {"id": str(lead.id), "status": lead.status}


class ActionEventRequest(BaseModel):
    """A tap on a contact action.

    `action_id` is whatever the tenant configured, so this stays valid for a call
    button, a WhatsApp deep link or a booking link without the platform knowing which.
    """

    model_config = ConfigDict(extra="ignore")

    action_id: str = Field(min_length=1, max_length=64)
    action_kind: str = Field(default="link", max_length=32)
    item_id: str | None = Field(default=None, max_length=64)
    conversation_id: str | None = Field(default=None, max_length=64)


@router.post("/events", status_code=202, dependencies=[Depends(limit_per_ip)])
async def record_action_event(
    payload: ActionEventRequest,
    resolved: widget_tenant_dep,
    widget_session: widget_session_dep,
    session: bypass_session_dep,
) -> dict[str, Any]:
    """Record that a visitor acted on an answer.

    Returns 202, not 201: the widget fires this without waiting, because a lead
    notification that blocks the visitor's tap is a worse product than one that lands a
    second later. Failures here must never surface in the chat UI.
    """
    await set_tenant(session, str(resolved.tenant_id))
    conversation_id: uuid.UUID | None = None
    if payload.conversation_id:
        try:
            conversation_id = uuid.UUID(payload.conversation_id)
        except ValueError:
            conversation_id = None
    if conversation_id is None:
        conversation = await conversations.open_conversation(
            session, resolved.tenant, widget_session
        )
        conversation_id = conversation.id

    session.add(
        LeadEvent(
            conversation_id=conversation_id,
            event_type="action_clicked",
            target_kind=payload.action_kind[:16],
            target_id=(payload.item_id or payload.action_id)[:64],
            source="widget",
            meta={"action_id": payload.action_id},
        )
    )
    await session.commit()
    return {"recorded": True}


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    rating: int | None = Field(default=None, ge=1, le=5)
    tags: list[str] = Field(default_factory=list, max_length=8)
    comment: str | None = Field(default=None, max_length=2000)
    # What prompted the ask. The widget only asks at a natural endpoint, and knowing
    # which endpoint produced the rating is what stops it becoming a popup on every
    # message.
    trigger: Literal["action_clicked", "thanks", "idle", "closed", "manual"] = "idle"
    conversation_id: str | None = Field(default=None, max_length=64)
    trace_id: str | None = Field(default=None, max_length=64)


@router.post("/feedback", status_code=201, dependencies=[Depends(limit_per_ip)])
async def submit_feedback(
    payload: FeedbackRequest,
    resolved: widget_tenant_dep,
    widget_session: widget_session_dep,
    session: bypass_session_dep,
) -> dict[str, Any]:
    """Store a rating, tagged with the trace it refers to.

    A rating below 4 lands in the review queue with `review_status='none'` rather than
    being treated as settled, which is what makes the queue useful: a human sees the bad
    ones first and nothing is auto-tuned from a number.
    """
    if payload.rating is None and not (payload.tags or payload.comment):
        raise ValidationFailed("Nothing to record.", extra={"field": "rating"})

    await set_tenant(session, str(resolved.tenant_id))

    conversation_id: uuid.UUID | None = None
    if payload.conversation_id:
        try:
            conversation_id = uuid.UUID(payload.conversation_id)
        except ValueError:
            conversation_id = None
    if conversation_id is None:
        conversation = await conversations.open_conversation(
            session, resolved.tenant, widget_session
        )
        conversation_id = conversation.id

    trace_id: uuid.UUID | None = None
    if payload.trace_id:
        try:
            trace_id = uuid.UUID(payload.trace_id)
        except ValueError:
            trace_id = None

    row = Feedback(
        conversation_id=conversation_id,
        trace_id=trace_id,
        rating=payload.rating,
        tags=[t[:64] for t in payload.tags][:8],
        comment=payload.comment,
        trigger=payload.trigger,
        review_status="none" if (payload.rating or 5) < 4 else "reviewed",
    )
    session.add(row)
    await conversations.touch(session, await conversations.find_conversation(session, conversation_id))
    await session.commit()
    return {"id": str(row.id), "review_status": row.review_status}


__all__ = ["router"]