"""Pydantic schemas for the analytics, metrics, and agent tracing domain."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


# -----------------------------------------------------------------------------
# Headline Overview & Telemetry Schemas
# -----------------------------------------------------------------------------

class OverviewMetricsResponse(BaseModel):
    """Headline health, usage, and catalog counters for the dashboard."""

    model_config = ConfigDict(extra="ignore")

    conversations: int = 0
    conversations_last_7d: int = 0
    conversations_prev_7d: int = 0
    closed_conversations: int = 0
    resolution_rate: str = "0%"
    messages: int = 0
    documents: int = 0
    chunks: int = 0
    indexed_chunks: int = 0
    content_gaps: int = 0
    api_keys: int = 0
    domains: int = 0
    tokens: int = 0
    cost_usd: float = 0.0
    leads: int = 0
    offerings: int = 0


class ContentGapResponse(BaseModel):
    """Knowledge gap identifying questions the agent could not answer."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    query: str
    occurrences: int
    last_seen_at: datetime
    asked_question: bool = False


class UsageRecordResponse(BaseModel):
    """Granular token accounting and cost record for an individual LLM turn."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str | None = None
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: int | None = None
    created_at: datetime


# -----------------------------------------------------------------------------
# LLM Observability & Trace Schemas
# -----------------------------------------------------------------------------

class ToolCallResponse(BaseModel):
    """Execution telemetry for a tool invoked during an agentic turn."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    step: int
    tool: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result_count: int
    result_ids: list[str] = Field(default_factory=list)
    ok: bool
    error_code: str | None = None
    latency_ms: int | None = None
    tokens: int = 0
    cost_usd: float = 0.0


class TraceSummaryResponse(BaseModel):
    """Compact summary of an LLM turn evaluation trace."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str | None = None
    user_message: str | None = None
    response: str | None = None
    status: str
    provider: str
    model: str | None = None
    latency_ms_total: int
    ttfb_ms: int | None = None
    input_tokens: int
    output_tokens: int
    cost_usd: float
    zero_result: bool
    retrieval_hits: int = 0
    understanding: dict[str, Any] | None = None
    error_code: str | None = None
    created_at: datetime


class TraceDetailResponse(TraceSummaryResponse):
    """Full turn trace including tool calls, model breakdown, and error diagnostics."""

    models: dict[str, Any] = Field(default_factory=dict)
    prompt_version_ids: list[str] = Field(default_factory=list)
    pack_version: str | None = None
    error_message: str | None = None
    tool_calls: list[ToolCallResponse] = Field(default_factory=list)


class ConversationOutcomesResponse(BaseModel):
    """Combined sentiment feedback and conversion events for a conversation."""

    model_config = ConfigDict(extra="ignore")

    conversation_id: str
    feedbacks: list[dict[str, Any]] = Field(default_factory=list)
    events: list[dict[str, Any]] = Field(default_factory=list)


class InsightItemResponse(BaseModel):
    """Actionable observation or suggestion generated from recent tenant activity."""

    model_config = ConfigDict(extra="ignore")

    title: str
    description: str
    severity: str = "medium"
