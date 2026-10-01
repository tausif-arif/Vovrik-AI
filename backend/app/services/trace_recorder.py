"""Turn-level trace persistence.

`sa_core.trace` is the system of record behind the admin trace viewer, the eval
harness and the cost report. The Langfuse mirror is optional; this is not. If this
file stops being called, the agent becomes impossible to evaluate, so the widget
turn path calls it on every outcome - success, degraded, and failure alike.

Writes go through the ORM (project rule: no raw SQL in business paths) and land in
the same transaction as the message they describe, so a committed assistant message
can never exist without the trace explaining it.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tracing import Trace


async def record_turn(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID | None,
    session_id: str,
    user_message: str | None,
    response_content: str | None,
    provider: str,
    model: str,
    status: str,
    latency_ms_total: int,
    latency_ms_first_token: int | None = None,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cost_usd: float = 0.0,
    steps: int = 0,
    retrieval_hits: int = 0,
    zero_result: bool = False,
    understanding: dict[str, Any] | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
    langfuse_trace_id: str | None = None,
) -> Trace:
    """Persist one turn. Returns the row so callers can link feedback to a trace id.

    `zero_result` drives the per-tenant content-gaps report, so it is computed by the
    caller from what retrieval actually returned rather than inferred here.

    Retrieval facts have no column of their own, so they ride along inside the
    `understanding` JSON rather than being dropped. Storing `null` until LangGraph
    lands would make the traces report read `0` hits for every turn, which is a
    different and much worse lie: a real zero vs. "never measured" look identical.
    """
    stored_understanding = {
        "retrieval_hits": retrieval_hits,
        **(understanding or {}),
    }
    trace = Trace(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        session_id=session_id,
        channel="widget",
        user_message=user_message,
        response_payload={"content": response_content} if response_content else None,
        provider=provider or "unknown",
        models={"compose": model} if model else {},
        status=status,
        latency_ms_total=latency_ms_total,
        latency_ms_first_token=latency_ms_first_token,
        ttfb_ms=latency_ms_first_token,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=cost_usd,
        steps=steps,
        zero_result=zero_result,
        understanding=stored_understanding,
        error_code=error_code,
        error_message=error_message,
        langfuse_trace_id=langfuse_trace_id,
    )
    session.add(trace)
    await session.flush()
    return trace
