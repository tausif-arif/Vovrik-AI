"""Database access repository for analytics, usage metrics, and agent tracing.

Encapsulates all SQL execution for overview dashboards, LLM cost accounting, and turn traces.
All queries are parameterized and scoped to the tenant.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.analytics.models import ContentGap, ToolCall, Trace, UsageRecord
from app.models.catalog import CatalogItem
from app.models.conversation import Conversation, Message
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.models.outcomes import Feedback, Lead, LeadEvent
from app.models.tenant import ApiKey, TenantDomain


class AnalyticsRepository:
    """Provides database statements for business metrics, cost analysis, and evaluation traces."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -------------------------------------------------------------------------
    # Dashboard Overview Counters & Spend
    # -------------------------------------------------------------------------

    async def get_overview_counters(self, tenant_id: uuid.UUID) -> dict[str, Any]:
        """Aggregate headline counters and usage spend for the authenticated tenant."""

        async def _count(model: Any, *conditions: Any) -> int:
            query = select(func.count()).select_from(model).where(model.tenant_id == tenant_id)
            for cond in conditions:
                query = query.where(cond)
            res = await self.session.execute(query)
            return int(res.scalar_one() or 0)

        # Spend and token totals
        spend_query = select(
            func.coalesce(func.sum(UsageRecord.cost_usd), 0.0)
        ).where(UsageRecord.tenant_id == tenant_id)
        total_spend = (await self.session.execute(spend_query)).scalar_one() or 0.0

        token_query = select(
            func.coalesce(func.sum(UsageRecord.input_tokens + UsageRecord.output_tokens), 0)
        ).where(UsageRecord.tenant_id == tenant_id)
        total_tokens = (await self.session.execute(token_query)).scalar_one() or 0

        # Conversation resolution & 7-day trend
        now = datetime.now(UTC)
        seven_days_ago = now - timedelta(days=7)
        fourteen_days_ago = now - timedelta(days=14)

        total_convs = await _count(Conversation, Conversation.channel != "internal")
        closed_convs = await _count(
            Conversation,
            Conversation.channel != "internal",
            Conversation.closed_at.is_not(None),
        )
        conversations_last_7d = await _count(
            Conversation,
            Conversation.channel != "internal",
            Conversation.created_at >= seven_days_ago,
        )
        conversations_prev_7d = await _count(
            Conversation,
            Conversation.channel != "internal",
            Conversation.created_at >= fourteen_days_ago,
            Conversation.created_at < seven_days_ago,
        )
        resolution_rate = (
            f"{round((closed_convs / total_convs * 100), 1)}%" if total_convs > 0 else "0%"
        )

        return {
            "conversations": total_convs,
            "conversations_last_7d": conversations_last_7d,
            "conversations_prev_7d": conversations_prev_7d,
            "closed_conversations": closed_convs,
            "resolution_rate": resolution_rate,
            "messages": await _count(Message),
            "documents": await _count(KnowledgeDocument),
            "chunks": await _count(KnowledgeChunk),
            "indexed_chunks": await _count(
                KnowledgeChunk, KnowledgeChunk.embedding_state == "indexed"
            ),
            "content_gaps": await _count(ContentGap),
            "api_keys": await _count(ApiKey, ApiKey.revoked_at.is_(None)),
            "domains": await _count(TenantDomain),
            "tokens": int(total_tokens),
            "cost_usd": round(float(total_spend), 4),
            "leads": await _count(Lead),
            "offerings": await _count(CatalogItem),
        }

    # -------------------------------------------------------------------------
    # Content Gaps & LLM Usage Records
    # -------------------------------------------------------------------------

    async def list_content_gaps(
        self, tenant_id: uuid.UUID, limit: int = 100
    ) -> Sequence[ContentGap]:
        """Fetch unanswered visitor questions ordered by frequency of occurrence."""
        stmt = (
            select(ContentGap)
            .where(ContentGap.tenant_id == tenant_id)
            .order_by(ContentGap.occurrences.desc(), ContentGap.last_seen_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_usage_records(
        self, tenant_id: uuid.UUID, limit: int = 100
    ) -> Sequence[UsageRecord]:
        """Fetch recent LLM call usage records ordered from newest to oldest."""
        stmt = (
            select(UsageRecord)
            .where(UsageRecord.tenant_id == tenant_id)
            .order_by(UsageRecord.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    # -------------------------------------------------------------------------
    # Turn Traces & Tool Observability
    # -------------------------------------------------------------------------

    async def list_traces(
        self, tenant_id: uuid.UUID, status: str | None = None, limit: int = 50
    ) -> Sequence[Trace]:
        """Fetch recent conversational turn traces for evaluation and quality monitoring."""
        query = select(Trace).where(Trace.tenant_id == tenant_id)
        if status:
            query = query.where(Trace.status == status)
        query = query.order_by(Trace.created_at.desc()).limit(limit)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_trace(
        self, tenant_id: uuid.UUID, trace_id: uuid.UUID
    ) -> Trace | None:
        """Fetch a specific evaluation trace by ID."""
        stmt = select(Trace).where(
            Trace.tenant_id == tenant_id,
            Trace.id == trace_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_trace_tool_calls(
        self, tenant_id: uuid.UUID, trace_id: uuid.UUID
    ) -> Sequence[ToolCall]:
        """Fetch tool executions recorded during an individual conversational turn."""
        stmt = (
            select(ToolCall)
            .where(
                ToolCall.tenant_id == tenant_id,
                ToolCall.trace_id == trace_id,
            )
            .order_by(ToolCall.step.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    # -------------------------------------------------------------------------
    # Conversation Outcomes (Feedback & Action Events)
    # -------------------------------------------------------------------------

    async def get_conversation_feedbacks(
        self, tenant_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Sequence[Feedback]:
        """Fetch feedback ratings recorded for a conversation."""
        stmt = (
            select(Feedback)
            .where(
                Feedback.tenant_id == tenant_id,
                Feedback.conversation_id == conversation_id,
            )
            .order_by(Feedback.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_conversation_events(
        self, tenant_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Sequence[LeadEvent]:
        """Fetch conversion action events recorded for a conversation."""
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
    # Insight Metrics Aggregation
    # -------------------------------------------------------------------------

    async def get_recent_content_gaps_count(
        self, tenant_id: uuid.UUID, since: datetime
    ) -> int:
        """Count unanswered visitor queries created since the given timestamp."""
        stmt = (
            select(func.count())
            .select_from(ContentGap)
            .where(
                ContentGap.tenant_id == tenant_id,
                ContentGap.created_at >= since,
            )
        )
        result = await self.session.execute(stmt)
        return int(result.scalar_one() or 0)

    async def get_recent_negative_feedback_count(
        self, tenant_id: uuid.UUID, since: datetime, max_rating: int = 2
    ) -> int:
        """Count negative visitor feedback ratings (1 or 2 stars) since timestamp."""
        stmt = (
            select(func.count())
            .select_from(Feedback)
            .where(
                Feedback.tenant_id == tenant_id,
                Feedback.rating <= max_rating,
                Feedback.created_at >= since,
            )
        )
        result = await self.session.execute(stmt)
        return int(result.scalar_one() or 0)
