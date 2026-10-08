"""Base LLM client interface and types."""

from __future__ import annotations

from app.llm.base import (
    LLMBadRequest,
    LLMChunk,
    LLMClient,
    LLMResult,
    LLMUnavailable,
    LLMUsage,
    Message,
    PRICES,
    Purpose,
    Role,
    Tier,
    ToolSpec,
    cost_usd,
    extract_json,
    priced_models_are_configured,
)

# Ergonomic aliases
LLMMessage = Message
LLMResponse = LLMResult
estimate_cost = cost_usd

__all__ = [
    "LLMBadRequest",
    "LLMChunk",
    "LLMClient",
    "LLMMessage",
    "LLMResponse",
    "LLMResult",
    "LLMUnavailable",
    "LLMUsage",
    "Message",
    "PRICES",
    "Purpose",
    "Role",
    "Tier",
    "ToolSpec",
    "cost_usd",
    "estimate_cost",
    "extract_json",
    "priced_models_are_configured",
]
