"""Unit and integration tests for the features/analytics module."""

import uuid
from decimal import Decimal
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.analytics.models import ContentGap, ToolCall, Trace, UsageRecord
from app.features.analytics.repository import AnalyticsRepository
from app.features.analytics.schemas import OverviewMetricsResponse
from app.features.analytics.service import AnalyticsService


def test_analytics_overview_schema_defaults():
    """Verify default values on OverviewMetricsResponse."""
    resp = OverviewMetricsResponse()
    assert resp.conversations == 0
    assert resp.resolution_rate == "0%"
    assert resp.cost_usd == 0.0
    assert resp.tokens == 0


@pytest.mark.asyncio
async def test_analytics_repository_metrics_and_traces(
    db_session: AsyncSession, make_tenant
):
    """Test repository overview aggregation and trace retrieval."""
    tenant = await make_tenant(name="Analytics Repo Tenant", slug="analytics-repo-tenant")
    repo = AnalyticsRepository(db_session)

    # 1. Check initial empty counters
    counters = await repo.get_overview_counters(tenant.id)
    assert counters["conversations"] == 0
    assert counters["cost_usd"] == 0.0

    # 2. Insert UsageRecord and ContentGap
    usage = UsageRecord(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        provider="groq",
        model="llama3",
        purpose="compose",
        input_tokens=150,
        output_tokens=50,
        cost_usd=Decimal("0.0025"),
        latency_ms=320,
    )
    gap = ContentGap(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        normalized_query="how to book spa appointment",
        query_hash="spa_booking_hash",
        asked_question=True,
        occurrences=3,
    )
    db_session.add_all([usage, gap])
    await db_session.flush()

    # 3. Check updated counters
    updated_counters = await repo.get_overview_counters(tenant.id)
    assert updated_counters["tokens"] == 200
    assert updated_counters["cost_usd"] == 0.0025
    assert updated_counters["content_gaps"] == 1

    # 4. List gaps and usage
    gaps = await repo.list_content_gaps(tenant.id)
    assert len(gaps) == 1
    assert gaps[0].normalized_query == "how to book spa appointment"

    usage_records = await repo.list_usage_records(tenant.id)
    assert len(usage_records) == 1
    assert usage_records[0].provider == "groq"

    # 5. Insert Trace and ToolCall
    trace = Trace(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        session_id="sess-xyz",
        user_message="Looking for presidential villa",
        status="completed",
        provider="groq",
        input_tokens=100,
        output_tokens=40,
        cost_usd=Decimal("0.001"),
        latency_ms_total=450,
        zero_result=False,
    )
    db_session.add(trace)
    await db_session.flush()

    call = ToolCall(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        trace_id=trace.id,
        step=1,
        tool_name="search_catalog",
        arguments={"query": "presidential villa"},
        result_count=1,
        ok=True,
    )
    db_session.add(call)
    await db_session.flush()

    # 6. Verify trace fetch with tool execution
    traces = await repo.list_traces(tenant.id)
    assert len(traces) == 1

    tool_calls = await repo.get_trace_tool_calls(tenant.id, trace.id)
    assert len(tool_calls) == 1
    assert tool_calls[0].tool_name == "search_catalog"


@pytest.mark.asyncio
async def test_analytics_service_orchestration(
    db_session: AsyncSession, make_tenant
):
    """Test AnalyticsService high-level methods and DTO mappings."""
    tenant = await make_tenant(name="Analytics Service Tenant", slug="analytics-service-tenant")
    service = AnalyticsService(db_session)

    # 1. Get overview
    overview = await service.get_overview(tenant.id)
    assert isinstance(overview, OverviewMetricsResponse)
    assert overview.resolution_rate == "0%"

    # 2. Add trace and verify detail mapping
    trace = Trace(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        session_id="sess-abc",
        user_message="Are pets allowed?",
        status="completed",
        provider="groq",
        input_tokens=80,
        output_tokens=30,
        cost_usd=Decimal("0.0005"),
        latency_ms_total=250,
        zero_result=False,
    )
    db_session.add(trace)
    await db_session.flush()

    trace_detail = await service.get_trace_detail(tenant.id, trace.id)
    assert trace_detail.id == str(trace.id)
    assert trace_detail.user_message == "Are pets allowed?"
    assert trace_detail.provider == "groq"

    # 3. Test generate_insights (empty case)
    empty_insights = await service.generate_insights(tenant.id, llm=None)
    assert empty_insights == []

    # 4. Add a content gap and test insights detection
    gap = ContentGap(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        normalized_query="do you have gluten free breakfast",
        query_hash="gf_breakfast_hash",
        asked_question=True,
        occurrences=2,
    )
    db_session.add(gap)
    await db_session.flush()

    insights = await service.generate_insights(tenant.id, llm=None)
    assert len(insights) >= 1
    assert "Unanswered Questions Detected" in insights[0].title
