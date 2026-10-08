"""FastAPI route definitions for analytics, headline KPIs, usage, and agent traces.

Endpoints:
----------
- GET /v1/admin/overview (headline numbers and token/spend totals)
- GET /v1/admin/content-gaps (unanswered questions by frequency)
- GET /v1/admin/usage (granular LLM call accounting)
- GET /v1/admin/traces (turn evaluation list)
- GET /v1/admin/traces/{trace_id} (detailed turn trace with tool executions)
- GET /v1/admin/conversations/{conversation_id}/outcomes (feedback and conversion events)
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import admin_session_dep as admin_session
from app.api.deps import claims_dep, llm_router_dep
from app.features.analytics.schemas import (
    ContentGapResponse,
    ConversationOutcomesResponse,
    InsightItemResponse,
    OverviewMetricsResponse,
    TraceDetailResponse,
    TraceSummaryResponse,
    UsageRecordResponse,
)
from app.features.analytics.service import AnalyticsService

router = APIRouter(tags=["analytics"])


# -----------------------------------------------------------------------------
# Dashboard Overview & Content Gaps
# -----------------------------------------------------------------------------

@router.get("/v1/admin/overview", response_model=OverviewMetricsResponse)
@router.get("/admin/overview", response_model=OverviewMetricsResponse)
async def get_overview(
    session: admin_session,
    claims: claims_dep,
) -> OverviewMetricsResponse:
    """Headline health, usage, and catalog counters for the dashboard."""
    service = AnalyticsService(session)
    return await service.get_overview(claims.tenant_id)


@router.get("/v1/admin/content-gaps", response_model=list[ContentGapResponse])
@router.get("/admin/content-gaps", response_model=list[ContentGapResponse])
async def list_content_gaps(
    session: admin_session,
    claims: claims_dep,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[ContentGapResponse]:
    """Questions the knowledge base could not answer, sorted by frequency."""
    service = AnalyticsService(session)
    return await service.list_content_gaps(claims.tenant_id, limit=limit)


# -----------------------------------------------------------------------------
# LLM Usage & Turn Evaluation Traces
# -----------------------------------------------------------------------------

@router.get("/v1/admin/usage", response_model=list[UsageRecordResponse])
@router.get("/admin/usage", response_model=list[UsageRecordResponse])
async def list_usage(
    session: admin_session,
    claims: claims_dep,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[UsageRecordResponse]:
    """Recent LLM calls to inspect cost and latency per conversation."""
    service = AnalyticsService(session)
    return await service.list_usage(claims.tenant_id, limit=limit)


@router.get("/v1/admin/traces", response_model=list[TraceSummaryResponse])
@router.get("/admin/traces", response_model=list[TraceSummaryResponse])
async def list_traces(
    session: admin_session,
    claims: claims_dep,
    status: Annotated[str | None, Query(description="Filter by: completed, failed, budget_exceeded")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[TraceSummaryResponse]:
    """Recent turns with evaluation metrics and retrieval hits."""
    service = AnalyticsService(session)
    return await service.list_traces(claims.tenant_id, status=status, limit=limit)


@router.get("/v1/admin/traces/{trace_id}", response_model=TraceDetailResponse)
@router.get("/admin/traces/{trace_id}", response_model=TraceDetailResponse)
async def get_trace(
    trace_id: uuid.UUID,
    session: admin_session,
    claims: claims_dep,
) -> TraceDetailResponse:
    """One conversational turn in full, including every tool call made."""
    service = AnalyticsService(session)
    return await service.get_trace_detail(claims.tenant_id, trace_id)


# -----------------------------------------------------------------------------
# Conversation Outcomes
# -----------------------------------------------------------------------------

@router.get(
    "/v1/admin/conversations/{conversation_id}/outcomes",
    response_model=ConversationOutcomesResponse,
)
@router.get(
    "/admin/conversations/{conversation_id}/outcomes",
    response_model=ConversationOutcomesResponse,
)
async def get_conversation_outcomes(
    conversation_id: uuid.UUID,
    session: admin_session,
    claims: claims_dep,
) -> ConversationOutcomesResponse:
    """Feedback and conversion action events for one conversation."""
    service = AnalyticsService(session)
    return await service.get_conversation_outcomes(claims.tenant_id, conversation_id)


# -----------------------------------------------------------------------------
# AI Intelligence Insights
# -----------------------------------------------------------------------------

@router.get("/v1/admin/insights", response_model=list[InsightItemResponse])
@router.get("/admin/insights", response_model=list[InsightItemResponse])
async def get_insights(
    session: admin_session,
    claims: claims_dep,
    llm: llm_router_dep,
) -> list[InsightItemResponse]:
    """Return prioritized, actionable AI insights for the dashboard."""
    service = AnalyticsService(session)
    return await service.generate_insights(claims.tenant_id, llm=llm)
