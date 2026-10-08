"""FastAPI route definitions for customer leads, action events, and feedback.

Endpoints:
----------
Public Widget Visitor Endpoints:
- POST /v1/widget/lead (capture enquiry, RFQ, or appointment)
- POST /v1/widget/events (track button clicks: WhatsApp, call, handoff)
- POST /v1/widget/feedback (submit star rating and comments)

Admin Dashboard Pipeline Endpoints:
- GET   /v1/admin/leads (list and filter leads)
- PATCH /v1/admin/leads/{lead_id} (update qualification stage and notes)
- GET   /v1/admin/leads/export (download leads CSV)
- GET   /v1/admin/feedback (view feedback review queue)
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import PlainTextResponse

from app.api.deps import (
    admin_session_dep as admin_session,
    bypass_session_dep,
    claims_dep,
    limit_per_ip,
    widget_session_dep,
    widget_tenant_dep,
)
from app.db.rls import set_tenant
from app.features.leads.schemas import (
    FeedbackCreateRequest,
    FeedbackResponse,
    LeadCreateRequest,
    LeadEventCreateRequest,
    LeadEventResponse,
    LeadResponse,
    LeadStatusUpdate,
)
from app.features.leads.service import LeadService
from app.services import conversations as legacy_conversations

router = APIRouter(tags=["leads"])


# -----------------------------------------------------------------------------
# Public Widget Visitor Endpoints
# -----------------------------------------------------------------------------

@router.post(
    "/v1/widget/lead",
    response_model=LeadResponse,
    status_code=201,
    dependencies=[Depends(limit_per_ip)],
)
async def capture_lead(
    payload: LeadCreateRequest,
    resolved: widget_tenant_dep,
    widget_session: widget_session_dep,
    session: bypass_session_dep,
) -> LeadResponse:
    """Capture a customer enquiry or appointment request from the chat widget."""
    await set_tenant(session, str(resolved.tenant_id))
    conv = await legacy_conversations.open_conversation(
        session, resolved.tenant, widget_session
    )

    service = LeadService(session)
    return await service.capture_lead(
        tenant_id=resolved.tenant_id,
        payload=payload,
        conversation_id=conv.id if conv else None,
    )


@router.post(
    "/v1/widget/events",
    response_model=LeadEventResponse,
    status_code=201,
    dependencies=[Depends(limit_per_ip)],
)
async def record_event(
    payload: LeadEventCreateRequest,
    resolved: widget_tenant_dep,
    session: bypass_session_dep,
) -> LeadEventResponse:
    """Record an intent action click (e.g. Call us, WhatsApp tap)."""
    await set_tenant(session, str(resolved.tenant_id))
    service = LeadService(session)
    return await service.record_event(tenant_id=resolved.tenant_id, payload=payload)


@router.post(
    "/v1/widget/feedback",
    response_model=FeedbackResponse,
    status_code=201,
    dependencies=[Depends(limit_per_ip)],
)
async def submit_feedback(
    payload: FeedbackCreateRequest,
    resolved: widget_tenant_dep,
    session: bypass_session_dep,
) -> FeedbackResponse:
    """Record post-conversation feedback rating."""
    await set_tenant(session, str(resolved.tenant_id))
    service = LeadService(session)
    return await service.submit_feedback(tenant_id=resolved.tenant_id, payload=payload)


# -----------------------------------------------------------------------------
# Admin Dashboard Pipeline Endpoints
# -----------------------------------------------------------------------------

@router.get("/v1/admin/leads", response_model=list[LeadResponse])
@router.get("/admin/leads", response_model=list[LeadResponse])
async def list_leads(
    session: admin_session,
    claims: claims_dep,
    status: Annotated[str | None, Query(description="Filter by pipeline stage")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[LeadResponse]:
    """List captured customer leads with optional status filter."""
    service = LeadService(session)
    return list(
        await service.list_leads(
            tenant_id=claims.tenant_id,
            status=status,
            limit=limit,
            offset=offset,
        )
    )


@router.patch("/v1/admin/leads/{lead_id}", response_model=LeadResponse)
@router.patch("/admin/leads/{lead_id}", response_model=LeadResponse)
async def update_lead_status(
    lead_id: uuid.UUID,
    payload: LeadStatusUpdate,
    session: admin_session,
    claims: claims_dep,
) -> LeadResponse:
    """Update pipeline qualification status and follow-up notes."""
    service = LeadService(session)
    return await service.update_lead_status(
        tenant_id=claims.tenant_id,
        lead_id=lead_id,
        payload=payload,
    )


@router.post("/v1/admin/leads/{lead_id}/forward", response_model=LeadResponse)
@router.post("/admin/leads/{lead_id}/forward", response_model=LeadResponse)
async def forward_lead(
    lead_id: uuid.UUID,
    session: admin_session,
    claims: claims_dep,
) -> LeadResponse:
    """Record that a lead was forwarded to owner or staff."""
    service = LeadService(session)
    return await service.forward_lead(
        tenant_id=claims.tenant_id,
        lead_id=lead_id,
        user_id=claims.user_id,
    )


@router.get("/v1/admin/leads/export")
@router.get("/admin/leads/export")
async def export_leads(
    session: admin_session,
    claims: claims_dep,
) -> Response:
    """Export all tenant leads as a downloadable CSV file."""
    service = LeadService(session)
    csv_content = await service.export_leads_csv(claims.tenant_id)
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="leads.csv"'},
    )


@router.get("/v1/admin/feedback", response_model=list[FeedbackResponse])
@router.get("/admin/feedback", response_model=list[FeedbackResponse])
async def list_feedback(
    session: admin_session,
    claims: claims_dep,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[FeedbackResponse]:
    """List visitor sentiment ratings and feedback comments."""
    service = LeadService(session)
    return list(
        await service.list_feedback(
            tenant_id=claims.tenant_id,
            limit=limit,
            offset=offset,
        )
    )


@router.post("/v1/admin/feedback/{feedback_id}/review", status_code=204)
@router.post("/admin/feedback/{feedback_id}/review", status_code=204)
async def review_feedback(
    feedback_id: uuid.UUID,
    session: admin_session,
    claims: claims_dep,
    review_status: str = Query(default="resolved", pattern="^(reviewed|dismissed|resolved|discarded|in_review|none)$"),
    note: str | None = Query(default=None, max_length=2000),
) -> None:
    """Mark feedback review queue item as handled or dismissed."""
    service = LeadService(session)
    await service.review_feedback(
        tenant_id=claims.tenant_id,
        feedback_id=feedback_id,
        review_status=review_status,
        user_id=claims.user_id,
        note=note,
    )
