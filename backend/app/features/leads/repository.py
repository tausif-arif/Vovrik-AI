"""Database access repository for customer leads, action events, and feedback.

All database queries are parameter-bound, scoped to the tenant_id, and strictly isolated
from the business service layer.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.leads.models import Feedback, Lead, LeadEvent


class LeadRepository:
    """Manages database access and persistence for leads and sentiment telemetry."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -------------------------------------------------------------------------
    # Lead Queries & Mutations
    # -------------------------------------------------------------------------

    async def create_lead(
        self,
        tenant_id: uuid.UUID,
        lead_type: str,
        conversation_id: uuid.UUID | None = None,
        contact_name: str | None = None,
        contact_phone: str | None = None,
        contact_email: str | None = None,
        notes: str | None = None,
        payload: dict[str, Any] | None = None,
        status: str = "new",
    ) -> Lead:
        """Create and persist a new customer lead."""
        lead = Lead(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            lead_type=lead_type,
            contact_name=contact_name,
            contact_phone=contact_phone,
            contact_email=contact_email,
            notes=notes,
            payload=payload or {},
            status=status,
        )
        self.session.add(lead)
        await self.session.flush()
        return lead

    async def get_lead(
        self, tenant_id: uuid.UUID, lead_id: uuid.UUID
    ) -> Lead | None:
        """Fetch a specific lead by ID, scoped to tenant."""
        stmt = select(Lead).where(
            Lead.tenant_id == tenant_id,
            Lead.id == lead_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_leads(
        self,
        tenant_id: uuid.UUID,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[Lead]:
        """Fetch tenant leads ordered from newest to oldest."""
        stmt = select(Lead).where(Lead.tenant_id == tenant_id)
        if status:
            stmt = stmt.where(Lead.status == status)

        stmt = stmt.order_by(Lead.created_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def count_leads(
        self, tenant_id: uuid.UUID, status: str | None = None
    ) -> int:
        """Count total leads matching optional status criteria."""
        stmt = select(func.count(Lead.id)).where(Lead.tenant_id == tenant_id)
        if status:
            stmt = stmt.where(Lead.status == status)
        result = await self.session.execute(stmt)
        return result.scalar_one() or 0

    async def update_lead_status(
        self,
        tenant_id: uuid.UUID,
        lead_id: uuid.UUID,
        status: str,
        notes: str | None = None,
    ) -> Lead | None:
        """Update lead qualification stage and optional notes."""
        lead = await self.get_lead(tenant_id, lead_id)
        if lead is None:
            return None

        lead.status = status
        if notes is not None:
            lead.notes = notes

        await self.session.flush()
        return lead

    async def get_all_leads_for_export(
        self, tenant_id: uuid.UUID
    ) -> Sequence[Lead]:
        """Fetch all tenant leads for CSV export."""
        stmt = select(Lead).where(Lead.tenant_id == tenant_id).order_by(Lead.created_at.desc())
        result = await self.session.execute(stmt)
        return result.scalars().all()

    # -------------------------------------------------------------------------
    # Lead Event & Conversion Attribution
    # -------------------------------------------------------------------------

    async def create_lead_event(
        self,
        tenant_id: uuid.UUID,
        event_type: str,
        lead_id: uuid.UUID | None = None,
        conversation_id: uuid.UUID | None = None,
        message_id: uuid.UUID | None = None,
        target_kind: str | None = None,
        target_id: uuid.UUID | None = None,
        source: str = "widget",
        meta: dict[str, Any] | None = None,
    ) -> LeadEvent:
        """Record an explicit visitor intent interaction."""
        event = LeadEvent(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            lead_id=lead_id,
            conversation_id=conversation_id,
            message_id=message_id,
            event_type=event_type,
            target_kind=target_kind,
            target_id=target_id,
            source=source,
            meta=meta or {},
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def list_events_for_conversation(
        self, tenant_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Sequence[LeadEvent]:
        """Fetch all action events linked to a specific conversation."""
        stmt = (
            select(LeadEvent)
            .where(
                LeadEvent.tenant_id == tenant_id,
                LeadEvent.conversation_id == conversation_id,
            )
            .order_by(LeadEvent.created_at.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    # -------------------------------------------------------------------------
    # Feedback & Sentiment
    # -------------------------------------------------------------------------

    async def create_feedback(
        self,
        tenant_id: uuid.UUID,
        rating: int | None = None,
        tags: list[str] | None = None,
        comment: str | None = None,
        trigger: str = "idle",
        conversation_id: uuid.UUID | None = None,
        message_id: uuid.UUID | None = None,
        review_status: str = "none",
    ) -> Feedback:
        """Save post-chat feedback from a visitor."""
        feedback = Feedback(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            message_id=message_id,
            rating=rating,
            tags=tags or [],
            comment=comment,
            trigger=trigger,
            review_status=review_status,
        )
        self.session.add(feedback)
        await self.session.flush()
        return feedback

    async def list_feedback(
        self,
        tenant_id: uuid.UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[Feedback]:
        """List feedback items ordered newest first."""
        stmt = (
            select(Feedback)
            .where(Feedback.tenant_id == tenant_id)
            .order_by(Feedback.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_feedback(
        self, tenant_id: uuid.UUID, feedback_id: uuid.UUID
    ) -> Feedback | None:
        """Fetch a feedback review item by ID scoped to tenant."""
        stmt = select(Feedback).where(
            Feedback.tenant_id == tenant_id,
            Feedback.id == feedback_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update_feedback_review(
        self,
        tenant_id: uuid.UUID,
        feedback_id: uuid.UUID,
        review_status: str,
        reviewed_by: uuid.UUID | None = None,
        note: str | None = None,
    ) -> Feedback | None:
        """Mark feedback queue item as reviewed or dismissed."""
        row = await self.get_feedback(tenant_id, feedback_id)
        if row is None:
            return None
        row.review_status = review_status
        row.reviewed_by = reviewed_by
        row.reviewed_at = datetime.now(UTC)
        if note:
            row.review_note = note
        await self.session.flush()
        return row
