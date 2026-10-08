"""Business logic and telemetry orchestration for analytics, overview counters, and LLM traces.

Coordinates:
------------
1. Dashboard Overview Metrics:
   - Aggregating conversations, resolution rates, document counts, and cumulative token spend.
2. Knowledge Base Content Gaps:
   - Analyzing unhandled visitor queries sorted by occurrence frequency.
3. LLM Accounting & Audit:
   - Tracking model invocations, provider breakdown, latency, and cost per turn.
4. Deep Agent Observability:
   - Providing turn-by-turn evaluation traces and tool execution diagnostics.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFound
from app.features.analytics.models import ContentGap, ToolCall, Trace, UsageRecord
from app.features.analytics.repository import AnalyticsRepository
from app.features.analytics.schemas import (
    ContentGapResponse,
    ConversationOutcomesResponse,
    InsightItemResponse,
    OverviewMetricsResponse,
    ToolCallResponse,
    TraceDetailResponse,
    TraceSummaryResponse,
    UsageRecordResponse,
)
from app.llm.base import Message as LLMMessage
from app.llm.router import LLMRouter


class AnalyticsService:
    """Coordinates business rules and reporting for tenant analytics and LLM traces."""

    def __init__(
        self, session: AsyncSession, repo: AnalyticsRepository | None = None
    ) -> None:
        self.session = session
        self.repo = repo or AnalyticsRepository(session)

    # -------------------------------------------------------------------------
    # Dashboard Headline Overview
    # -------------------------------------------------------------------------

    async def get_overview(self, tenant_id: uuid.UUID) -> OverviewMetricsResponse:
        """Fetch consolidated headline numbers and metrics for the tenant dashboard."""
        counters = await self.repo.get_overview_counters(tenant_id)
        return OverviewMetricsResponse(**counters)

    # -------------------------------------------------------------------------
    # Content Gaps & LLM Usage Records
    # -------------------------------------------------------------------------

    async def list_content_gaps(
        self, tenant_id: uuid.UUID, limit: int = 100
    ) -> list[ContentGapResponse]:
        """Fetch questions the agent could not answer, sorted by frequency of occurrence."""
        gaps = await self.repo.list_content_gaps(tenant_id, limit=limit)
        return [
            ContentGapResponse(
                id=str(g.id),
                query=g.normalized_query,
                occurrences=g.occurrences,
                last_seen_at=g.last_seen_at,
                asked_question=g.asked_question,
            )
            for g in gaps
        ]

    async def list_usage(
        self, tenant_id: uuid.UUID, limit: int = 100
    ) -> list[UsageRecordResponse]:
        """Fetch granular LLM call accounting records."""
        records = await self.repo.list_usage_records(tenant_id, limit=limit)
        return [
            UsageRecordResponse(
                id=str(r.id),
                conversation_id=str(r.conversation_id) if r.conversation_id else None,
                provider=r.provider,
                model=r.model,
                input_tokens=r.input_tokens,
                output_tokens=r.output_tokens,
                cost_usd=float(r.cost_usd),
                latency_ms=r.latency_ms,
                created_at=r.created_at,
            )
            for r in records
        ]

    # -------------------------------------------------------------------------
    # Evaluation Traces & Tool Observability
    # -------------------------------------------------------------------------

    async def list_traces(
        self, tenant_id: uuid.UUID, status: str | None = None, limit: int = 50
    ) -> list[TraceSummaryResponse]:
        """Fetch recent turns with evaluation metrics."""
        traces = await self.repo.list_traces(tenant_id, status=status, limit=limit)
        return [self._to_trace_summary(t) for t in traces]

    async def get_trace_detail(
        self, tenant_id: uuid.UUID, trace_id: uuid.UUID
    ) -> TraceDetailResponse:
        """Fetch a specific turn trace in full, including every tool call."""
        trace = await self.repo.get_trace(tenant_id, trace_id)
        if trace is None:
            raise NotFound(f"Trace {trace_id} not found")

        calls = await self.repo.get_trace_tool_calls(tenant_id, trace.id)
        tool_call_responses = [
            ToolCallResponse(
                id=str(c.id),
                step=c.step,
                tool=c.tool_name,
                arguments=c.arguments or {},
                result_count=c.result_count,
                result_ids=[str(v) for v in (c.result_ids or [])],
                ok=c.ok,
                error_code=c.error_code,
                latency_ms=c.latency_ms,
                tokens=c.tokens,
                cost_usd=float(c.cost_usd),
            )
            for c in calls
        ]

        summary = self._to_trace_summary(trace)
        return TraceDetailResponse(
            **summary.model_dump(),
            models=trace.models or {},
            prompt_version_ids=[str(v) for v in (trace.prompt_version_ids or [])],
            pack_version=trace.pack_version,
            error_message=trace.error_message,
            tool_calls=tool_call_responses,
        )

    # -------------------------------------------------------------------------
    # Conversation Outcomes
    # -------------------------------------------------------------------------

    async def get_conversation_outcomes(
        self, tenant_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> ConversationOutcomesResponse:
        """Retrieve feedback ratings and conversion actions for one conversation."""
        feedbacks = await self.repo.get_conversation_feedbacks(tenant_id, conversation_id)
        events = await self.repo.get_conversation_events(tenant_id, conversation_id)

        feedback_dicts = [
            {
                "id": str(fb.id),
                "rating": fb.rating,
                "tags": fb.tags,
                "comment": fb.comment,
                "created_at": fb.created_at.isoformat() if fb.created_at else None,
            }
            for fb in feedbacks
        ]

        event_dicts = [
            {
                "id": str(ev.id),
                "event_type": ev.event_type,
                "target_kind": ev.target_kind,
                "target_id": str(ev.target_id) if ev.target_id else None,
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
            }
            for ev in events
        ]

        return ConversationOutcomesResponse(
            conversation_id=str(conversation_id),
            feedbacks=feedback_dicts,
            events=event_dicts,
        )

    # -------------------------------------------------------------------------
    # AI Intelligence Insights
    # -------------------------------------------------------------------------

    async def generate_insights(
        self, tenant_id: uuid.UUID, llm: LLMRouter | None = None
    ) -> list[InsightItemResponse]:
        """Synthesize actionable weekly intelligence from feedback and content gaps."""
        now = datetime.now(UTC)
        last_week = now - timedelta(days=7)

        gaps_count = await self.repo.get_recent_content_gaps_count(tenant_id, since=last_week)
        negative_feedback = await self.repo.get_recent_negative_feedback_count(
            tenant_id, since=last_week, max_rating=2
        )

        if gaps_count == 0 and negative_feedback == 0:
            return []

        if llm is None:
            insights: list[InsightItemResponse] = []
            if gaps_count > 0:
                insights.append(
                    InsightItemResponse(
                        title="Unanswered Questions Detected",
                        description=f"There were {gaps_count} questions the agent could not answer this week. Adding knowledge articles will improve resolution.",
                        severity="high",
                    )
                )
            if negative_feedback > 0:
                insights.append(
                    InsightItemResponse(
                        title="Low Satisfaction Ratings",
                        description=f"Received {negative_feedback} negative ratings this week. Review transcripts to adjust tone and responses.",
                        severity="medium",
                    )
                )
            return insights

        prompt = f"""You are an AI business analyst reviewing weekly metrics for a customer-facing AI agent.

Data from the last 7 days:
- New unanswered questions (content gaps): {gaps_count}
- Negative feedback ratings (1 or 2 stars): {negative_feedback}

Generate 1 or 2 prioritized, actionable insights in JSON format.
Return a list of JSON objects with these fields:
- title: Short, engaging title.
- description: A clear, data-backed narration of what the numbers mean and what action the owner should take. Do not invent numbers.
- severity: "high", "medium", or "low".

Example output:
[
  {{"title": "Unanswered Questions Detected", "description": "There were {gaps_count} new questions the agent couldn't answer. Add answers to the knowledge base to improve the agent.", "severity": "high"}}
]

ONLY output the raw JSON array.
"""
        try:
            result = await llm.complete(
                [LLMMessage(role="user", content=prompt)],
                tier="fast",
                purpose="general",
                json_mode=True,
            )
            data = json.loads(result.text)
            if isinstance(data, list):
                return [
                    InsightItemResponse(
                        title=item.get("title", "Insight"),
                        description=item.get("description", ""),
                        severity=item.get("severity", "medium"),
                    )
                    for item in data
                    if isinstance(item, dict)
                ]
        except Exception:
            pass

        fallback_insights: list[InsightItemResponse] = []
        if gaps_count > 0:
            fallback_insights.append(
                InsightItemResponse(
                    title="Unanswered Questions Detected",
                    description=f"There were {gaps_count} questions the agent could not answer this week. Adding knowledge articles will improve resolution.",
                    severity="high",
                )
            )
        if negative_feedback > 0:
            fallback_insights.append(
                InsightItemResponse(
                    title="Low Satisfaction Ratings",
                    description=f"Received {negative_feedback} negative ratings this week. Review transcripts to adjust tone and responses.",
                    severity="medium",
                )
            )
        return fallback_insights

    # -------------------------------------------------------------------------
    # Helper Mappings
    # -------------------------------------------------------------------------

    def _to_trace_summary(self, trace: Trace) -> TraceSummaryResponse:
        """Map Trace database entity to TraceSummaryResponse schema."""
        return TraceSummaryResponse(
            id=str(trace.id),
            conversation_id=str(trace.conversation_id) if trace.conversation_id else None,
            user_message=trace.user_message,
            response=(trace.response_payload or {}).get("content"),
            status=trace.status,
            provider=trace.provider,
            model=(trace.models or {}).get("compose"),
            latency_ms_total=trace.latency_ms_total,
            ttfb_ms=trace.ttfb_ms,
            input_tokens=trace.input_tokens,
            output_tokens=trace.output_tokens,
            cost_usd=float(trace.cost_usd),
            zero_result=trace.zero_result,
            retrieval_hits=(trace.understanding or {}).get("retrieval_hits", 0),
            understanding=trace.understanding,
            error_code=trace.error_code,
            created_at=trace.created_at,
        )
