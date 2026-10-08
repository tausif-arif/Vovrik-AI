"""Domain service orchestrating customer leads, action clicks, and feedback telemetry.

Handles:
--------
1. Visitor-side Lead Ingestion:
   - Ensuring actionable contact criteria are satisfied.
   - Creating the lead record and corresponding conversion attribution event.
2. Visitor Sentiment Tracking:
   - Validating star ratings.
   - Automatically routing negative ratings (<= 2 stars) into the operator review queue.
3. Administrative Lead Pipeline:
   - Filtering leads by pipeline stages (new, contacted, qualified, won, lost, spam).
   - Updating pipeline states.
   - Generating standard CSV export transcripts.
"""

from __future__ import annotations

import csv
import io
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFound, ValidationFailed
from app.features.leads.models import Feedback, Lead, LeadEvent
from app.features.leads.repository import LeadRepository
from app.features.leads.schemas import (
    FeedbackCreateRequest,
    FeedbackResponse,
    LeadCreateRequest,
    LeadEventCreateRequest,
    LeadEventResponse,
    LeadResponse,
    LeadStatusUpdate,
)


class LeadService:
    """Coordinates business rules and workflows for customer leads and visitor feedback."""

    def __init__(self, session: AsyncSession, repo: LeadRepository | None = None) -> None:
        self.session = session
        self.repo = repo or LeadRepository(session)

    # -------------------------------------------------------------------------
    # Public Visitor Ingestion Workflows
    # -------------------------------------------------------------------------

    async def capture_lead(
        self,
        tenant_id: uuid.UUID,
        payload: LeadCreateRequest,
        conversation_id: uuid.UUID | None = None,
    ) -> LeadResponse:
        """Process a lead submission from the visitor chat widget."""
        has_contact_info = bool(payload.phone or payload.email)
        has_actionable_details = bool(payload.notes or payload.payload)

        # A lead must contain either a contact channel or a detailed note/payload to follow up on
        if not (has_contact_info or has_actionable_details):
            raise ValidationFailed(
                "A lead requires a phone number, email address, or specific inquiry message.",
                extra={"field": "phone"},
            )

        lead = await self.repo.create_lead(
            tenant_id=tenant_id,
            lead_type=payload.lead_type,
            conversation_id=conversation_id,
            contact_name=payload.name,
            contact_phone=payload.phone,
            contact_email=payload.email,
            notes=payload.notes,
            payload=payload.payload,
            status="new",
        )

        # Record conversion event attributing the submission
        event_type = f"{payload.lead_type}_submit" if payload.lead_type in ("rfq", "appointment") else "enquiry_submit"
        await self.repo.create_lead_event(
            tenant_id=tenant_id,
            lead_id=lead.id,
            conversation_id=conversation_id,
            event_type=event_type,
            source="widget",
            meta={"has_phone": bool(payload.phone), "has_email": bool(payload.email)},
        )

        await self.session.flush()
        return self._to_lead_response(lead)

    async def record_event(
        self,
        tenant_id: uuid.UUID,
        payload: LeadEventCreateRequest,
    ) -> LeadEventResponse:
        """Record high-intent visitor action (e.g. WhatsApp click, phone call tap)."""
        event = await self.repo.create_lead_event(
            tenant_id=tenant_id,
            event_type=payload.event_type,
            conversation_id=payload.conversation_id,
            message_id=payload.message_id,
            target_kind=payload.target_kind,
            target_id=payload.target_id,
            source=payload.source,
            meta=payload.meta,
        )
        await self.session.flush()
        return LeadEventResponse(
            id=str(event.id),
            event_type=event.event_type,
            conversation_id=str(event.conversation_id) if event.conversation_id else None,
            source=event.source,
            created_at=event.created_at,
        )

    async def submit_feedback(
        self,
        tenant_id: uuid.UUID,
        payload: FeedbackCreateRequest,
    ) -> FeedbackResponse:
        """Capture visitor satisfaction rating and route poor ratings to the review queue."""
        # Low ratings automatically queue for operator triage
        review_status = "queued" if payload.rating and payload.rating <= 2 else "none"

        feedback = await self.repo.create_feedback(
            tenant_id=tenant_id,
            rating=payload.rating,
            tags=payload.tags,
            comment=payload.comment,
            trigger=payload.trigger,
            conversation_id=payload.conversation_id,
            message_id=payload.message_id,
            review_status=review_status,
        )
        await self.session.flush()
        return FeedbackResponse(
            id=str(feedback.id),
            rating=feedback.rating,
            tags=feedback.tags,
            comment=feedback.comment,
            review_status=feedback.review_status,
            created_at=feedback.created_at,
        )

    # -------------------------------------------------------------------------
    # Admin Pipeline Management
    # -------------------------------------------------------------------------

    async def list_leads(
        self,
        tenant_id: uuid.UUID,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[LeadResponse]:
        """Fetch leads for tenant dashboard ordered newest first."""
        leads = await self.repo.list_leads(tenant_id, status=status, limit=limit, offset=offset)
        return [self._to_lead_response(lead) for lead in leads]

    async def update_lead_status(
        self,
        tenant_id: uuid.UUID,
        lead_id: uuid.UUID,
        payload: LeadStatusUpdate,
    ) -> LeadResponse:
        """Update lead qualification stage or add follow-up notes."""
        lead = await self.repo.update_lead_status(
            tenant_id=tenant_id,
            lead_id=lead_id,
            status=payload.status,
            notes=payload.notes,
        )
        if lead is None:
            raise NotFound(f"Lead {lead_id} not found")

        await self.session.flush()
        return self._to_lead_response(lead)

    async def forward_lead(
        self,
        tenant_id: uuid.UUID,
        lead_id: uuid.UUID,
        user_id: uuid.UUID | None = None,
    ) -> LeadResponse:
        """Mark a lead as forwarded to business staff."""
        lead = await self.repo.get_lead(tenant_id, lead_id)
        if lead is None:
            raise NotFound(f"Lead {lead_id} not found")

        if lead.status == "new":
            lead.status = "contacted"
        lead.forwarded_at = datetime.now(UTC)
        await self.repo.create_lead_event(
            tenant_id=tenant_id,
            lead_id=lead.id,
            event_type="handoff_request",
            source="admin",
            meta={"by": str(user_id)} if user_id else {},
        )
        await self.session.flush()
        return self._to_lead_response(lead)

    async def list_feedback(
        self,
        tenant_id: uuid.UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[FeedbackResponse]:
        """Fetch recorded feedback records."""
        records = await self.repo.list_feedback(tenant_id, limit=limit, offset=offset)
        return [
            FeedbackResponse(
                id=str(fb.id),
                rating=fb.rating,
                tags=fb.tags,
                comment=fb.comment,
                review_status=fb.review_status,
                created_at=fb.created_at,
            )
            for fb in records
        ]

    async def review_feedback(
        self,
        tenant_id: uuid.UUID,
        feedback_id: uuid.UUID,
        review_status: str,
        user_id: uuid.UUID | None = None,
        note: str | None = None,
    ) -> FeedbackResponse:
        """Mark a visitor feedback item as reviewed or dismissed."""
        # Normalize status to match DB check constraint:
        # ('none','queued','in_review','resolved','promoted_to_eval','discarded')
        status_map = {
            "reviewed": "resolved",
            "dismissed": "discarded",
        }
        normalized_status = status_map.get(review_status, review_status)

        row = await self.repo.update_feedback_review(
            tenant_id=tenant_id,
            feedback_id=feedback_id,
            review_status=normalized_status,
            reviewed_by=user_id,
            note=note,
        )
        if row is None:
            raise NotFound("feedback", str(feedback_id))
        await self.session.commit()
        return FeedbackResponse(
            id=str(row.id),
            rating=row.rating,
            tags=row.tags,
            comment=row.comment,
            review_status=row.review_status,
            created_at=row.created_at,
        )

    async def export_leads_csv(self, tenant_id: uuid.UUID) -> str:
        """Generate formatted CSV string of all tenant leads."""
        leads = await self.repo.get_all_leads_for_export(tenant_id)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["ID", "Created At", "Type", "Name", "Phone", "Email", "Status", "Notes"])

        for lead in leads:
            writer.writerow([
                str(lead.id),
                lead.created_at.isoformat() if lead.created_at else "",
                lead.lead_type,
                lead.contact_name or "",
                lead.contact_phone or "",
                lead.contact_email or "",
                lead.status,
                lead.notes or "",
            ])

        return output.getvalue()

    # -------------------------------------------------------------------------
    # Response Model Helper
    # -------------------------------------------------------------------------

    def _to_lead_response(self, lead: Lead) -> LeadResponse:
        """Map ORM entity to API response model."""
        return LeadResponse(
            id=str(lead.id),
            lead_type=lead.lead_type,
            conversation_id=str(lead.conversation_id) if lead.conversation_id else None,
            contact_name=lead.contact_name,
            contact_phone=lead.contact_phone,
            contact_email=lead.contact_email,
            notes=lead.notes,
            payload=lead.payload or {},
            status=lead.status,
            created_at=lead.created_at,
        )
