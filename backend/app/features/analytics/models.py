"""Analytics, Usage, and LLM Observability Database Models.

Entities:
---------
1. UsageRecord:
   - Token accounting and cost breakdown per LLM call (provider, model, input/output tokens, cost).
2. Trace:
   - Deep conversational turn observability (latency, TTFB, status, token counts, zero-result retrieval flags).
3. ToolCall:
   - Fine-grained tool execution traces recorded during agentic turns (arguments, output count, latency, tokens).
4. ContentGap:
   - Unanswered visitor queries identifying gaps in the tenant's knowledge base and catalog.
"""

from __future__ import annotations

from app.models.outcomes import Feedback
from app.models.tracing import ContentGap, ToolCall, Trace, UsageRecord

__all__ = [
    "ContentGap",
    "Feedback",
    "ToolCall",
    "Trace",
    "UsageRecord",
]
