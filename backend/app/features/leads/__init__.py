"""Leads, Actions, and Feedback Feature Package.

Contains:
---------
- `models.py`: Database models (`Lead`, `LeadEvent`, `Feedback`)
- `schemas.py`: Pydantic request and response schemas
- `repository.py`: Parameter-bound database access via `LeadRepository`
- `service.py`: Business logic, lead capture, and pipeline orchestration via `LeadService`
- `routes.py`: FastAPI endpoints for public widget and admin dashboard
"""

from __future__ import annotations

from app.features.leads.models import Feedback, Lead, LeadEvent
from app.features.leads.repository import LeadRepository
from app.features.leads.routes import router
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

__all__ = [
    "Lead",
    "LeadEvent",
    "Feedback",
    "LeadRepository",
    "LeadService",
    "router",
    "LeadCreateRequest",
    "LeadResponse",
    "LeadStatusUpdate",
    "LeadEventCreateRequest",
    "LeadEventResponse",
    "FeedbackCreateRequest",
    "FeedbackResponse",
]
