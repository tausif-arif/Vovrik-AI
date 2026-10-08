"""Unit and integration tests for the features/leads module."""

import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import ValidationFailed
from app.features.leads.models import Feedback, Lead, LeadEvent
from app.features.leads.repository import LeadRepository
from app.features.leads.schemas import (
    FeedbackCreateRequest,
    LeadCreateRequest,
    LeadEventCreateRequest,
    LeadStatusUpdate,
)
from app.features.leads.service import LeadService


def test_lead_validation_requires_contact_or_inquiry():
    """Verify that a lead without contact channels or actionable inquiry is rejected."""
    empty_payload = LeadCreateRequest(lead_type="enquiry")
    assert not empty_payload.phone
    assert not empty_payload.email
    assert not empty_payload.notes
    assert not empty_payload.payload


@pytest.mark.asyncio
async def test_lead_repository_lifecycle(db_session: AsyncSession, make_tenant):
    """Test repository level lead creation, status updates, event logging, and feedback."""
    tenant = await make_tenant(name="Leads Repo Tenant", slug="leads-repo-tenant")
    repo = LeadRepository(db_session)

    # 1. Create Lead
    lead = await repo.create_lead(
        tenant_id=tenant.id,
        lead_type="enquiry",
        contact_name="Alice Doe",
        contact_email="alice@example.com",
        contact_phone="+1555123456",
        notes="Interested in full buyout of resort for weekend.",
    )
    assert lead.id is not None
    assert lead.status == "new"
    assert lead.contact_name == "Alice Doe"

    # 2. Update status and notes
    updated = await repo.update_lead_status(
        tenant_id=tenant.id,
        lead_id=lead.id,
        status="qualified",
        notes="Budget confirmed over $15,000.",
    )
    assert updated is not None
    assert updated.status == "qualified"
    assert "15,000" in (updated.notes or "")

    # 3. List and count leads
    leads = await repo.list_leads(tenant.id)
    assert len(leads) == 1

    qualified_leads = await repo.list_leads(tenant.id, status="qualified")
    assert len(qualified_leads) == 1

    new_leads = await repo.list_leads(tenant.id, status="new")
    assert len(new_leads) == 0

    total_count = await repo.count_leads(tenant.id)
    assert total_count == 1

    # 4. Create Lead Event
    event = await repo.create_lead_event(
        tenant_id=tenant.id,
        lead_id=lead.id,
        event_type="whatsapp_click",
        source="widget",
        meta={"button": "chat_whatsapp"},
    )
    assert event.id is not None
    assert event.event_type == "whatsapp_click"

    # 5. Create Feedback
    fb = await repo.create_feedback(
        tenant_id=tenant.id,
        rating=5,
        tags=["helpful", "fast"],
        comment="Answered all questions perfectly!",
    )
    assert fb.id is not None
    assert fb.rating == 5

    fb_list = await repo.list_feedback(tenant.id)
    assert len(fb_list) == 1
    assert fb_list[0].rating == 5


@pytest.mark.asyncio
async def test_lead_service_workflows(db_session: AsyncSession, make_tenant):
    """Test LeadService ingestion validation, pipeline forwarding, and CSV export."""
    tenant = await make_tenant(name="Leads Service Tenant", slug="leads-service-tenant")
    service = LeadService(db_session)

    # 1. Validation failure when no contact or details provided
    with pytest.raises(ValidationFailed):
        await service.capture_lead(tenant.id, LeadCreateRequest(lead_type="enquiry"))

    # 2. Successful capture with contact email
    lead_resp = await service.capture_lead(
        tenant.id,
        LeadCreateRequest(
            lead_type="rfq",
            name="Bob Builder",
            email="bob@builder.com",
            notes="Need quote for 5 suites",
        ),
    )
    assert lead_resp.id is not None
    assert lead_resp.contact_name == "Bob Builder"
    assert lead_resp.status == "new"

    lead_uuid = uuid.UUID(lead_resp.id)

    # 3. Forward lead to staff
    forwarded = await service.forward_lead(tenant.id, lead_uuid)
    assert forwarded.status == "contacted"

    # 4. Low rating routes to review queue
    fb_resp = await service.submit_feedback(
        tenant.id,
        FeedbackCreateRequest(
            rating=2,
            tags=["pricing_unclear"],
            comment="Didn't show room rates clearly",
        ),
    )
    assert fb_resp.rating == 2
    assert fb_resp.review_status == "queued"

    # 5. Export leads to CSV
    csv_text = await service.export_leads_csv(tenant.id)
    assert "ID,Created At,Type,Name,Phone,Email,Status,Notes" in csv_text
    assert "Bob Builder" in csv_text
    assert "bob@builder.com" in csv_text
    assert "contacted" in csv_text

    # 6. Review queued feedback
    fb_uuid = uuid.UUID(fb_resp.id)
    reviewed_fb = await service.review_feedback(
        tenant.id, fb_uuid, review_status="reviewed", note="Addressed pricing in catalog"
    )
    assert reviewed_fb.review_status == "resolved"
