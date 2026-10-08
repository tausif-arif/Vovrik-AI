"""Pydantic schemas for the leads, action events, and feedback domain."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# -----------------------------------------------------------------------------
# Visitor Lead Submission & Event Tracking Schemas
# -----------------------------------------------------------------------------

class LeadCreateRequest(BaseModel):
    """Visitor contact submission from public widget or modal."""

    model_config = ConfigDict(extra="ignore")

    lead_type: str = Field(default="enquiry", max_length=64)
    name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=320)
    notes: str | None = Field(default=None, max_length=4000)
    payload: dict[str, Any] = Field(default_factory=dict)


class LeadEventCreateRequest(BaseModel):
    """High-intent conversion event emitted by visitor browser."""

    model_config = ConfigDict(extra="ignore")

    event_type: str = Field(
        ...,
        description="One of: whatsapp_click, call_click, enquiry_submit, rfq_submit, appointment_submit, handoff_request, item_view, result_click",
    )
    conversation_id: uuid.UUID | None = None
    message_id: uuid.UUID | None = None
    target_kind: Literal["tenant", "item"] | None = None
    target_id: uuid.UUID | None = None
    source: str = Field(default="widget", max_length=16)
    meta: dict[str, Any] = Field(default_factory=dict)


class FeedbackCreateRequest(BaseModel):
    """Star rating and review tags submitted by a visitor."""

    model_config = ConfigDict(extra="ignore")

    rating: int | None = Field(default=None, ge=1, le=5)
    tags: list[str] = Field(default_factory=list)
    comment: str | None = Field(default=None, max_length=2000)
    trigger: Literal["idle", "action_click", "thanks", "widget_close", "manual", "handoff"] = "idle"
    conversation_id: uuid.UUID | None = None
    message_id: uuid.UUID | None = None


# -----------------------------------------------------------------------------
# Admin Dashboard Presentation Schemas
# -----------------------------------------------------------------------------

class LeadResponse(BaseModel):
    """Detailed view of a captured customer lead."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    lead_type: str
    conversation_id: str | None = None
    contact_name: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    notes: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    status: str
    created_at: datetime


class LeadStatusUpdate(BaseModel):
    """Payload to transition a lead through the sales pipeline."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["new", "contacted", "qualified", "won", "lost", "spam"]
    notes: str | None = None


class LeadEventResponse(BaseModel):
    """Recorded interaction event."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    event_type: str
    conversation_id: str | None = None
    source: str
    created_at: datetime


class FeedbackResponse(BaseModel):
    """Admin dashboard view of visitor sentiment."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    rating: int | None = None
    tags: list[str] = Field(default_factory=list)
    comment: str | None = None
    review_status: str
    created_at: datetime
