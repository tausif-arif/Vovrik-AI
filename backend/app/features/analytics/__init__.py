"""Analytics, Usage, and LLM Observability Feature Package.

Contains:
---------
- `models.py`: Database models (`ContentGap`, `ToolCall`, `Trace`, `UsageRecord`)
- `schemas.py`: Pydantic request and response schemas
- `repository.py`: Parameter-bound database access via `AnalyticsRepository`
- `service.py`: Business logic and reporting via `AnalyticsService`
- `routes.py`: FastAPI endpoints for dashboard overview, content gaps, usage, traces, and outcomes
"""

from __future__ import annotations

from app.features.analytics.models import ContentGap, ToolCall, Trace, UsageRecord
from app.features.analytics.repository import AnalyticsRepository
from app.features.analytics.routes import router
from app.features.analytics.schemas import (
    ContentGapResponse,
    ConversationOutcomesResponse,
    OverviewMetricsResponse,
    ToolCallResponse,
    TraceDetailResponse,
    TraceSummaryResponse,
    UsageRecordResponse,
)
from app.features.analytics.service import AnalyticsService

__all__ = [
    "ContentGap",
    "ToolCall",
    "Trace",
    "UsageRecord",
    "AnalyticsRepository",
    "AnalyticsService",
    "router",
    "OverviewMetricsResponse",
    "ContentGapResponse",
    "UsageRecordResponse",
    "ToolCallResponse",
    "TraceSummaryResponse",
    "TraceDetailResponse",
    "ConversationOutcomesResponse",
]
