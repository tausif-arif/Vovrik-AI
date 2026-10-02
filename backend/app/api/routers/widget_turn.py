"""The agent turn: one visitor message in, one streamed answer out.

This is the product. Everything else in the gateway exists so this endpoint can be
reached with a verified key, a verified session and a tenant-scoped database.

Three decisions shape the code:

- **A provider outage produces a contact-action frame, not an error response.** The
  widget already has a rendering path for "I could not answer, here is how to reach
  us", and showing that beats showing a broken chat box. The failure is logged and
  traced, never silently swallowed.
- **The visitor's message is committed before the provider is called.** If the
  provider is down and we fall back, the conversation still holds what was asked. A
  visitor who retries after an outage should not have to type it twice.
- **Streamed token counts are estimated, and the estimate is labelled as one.**
  Groq sends no usage block on a streamed response. Re-issuing the call non-streamed
  purely for accounting would cost more than the precision is worth, so the count is
  derived from characters and stored with `estimated_usage` set in the row's meta.
"""

from __future__ import annotations

import hashlib
import time
import uuid
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    bypass_session_dep,
    limit_per_ip,
    llm_router_dep,
    settings_dep,
    widget_session_dep,
    widget_tenant_dep,
)
from app.config import Settings
from app.db.rls import set_tenant
from app.errors import RateLimited, ValidationFailed
from app.integrations.metrics import RATE_LIMITED as RATE_LIMITED_METRIC
from app.integrations.tracing import Span, Tracer
from app.llm.base import LLMResult, LLMUnavailable, LLMUsage, Message
from app.llm.router import LLMRouter
from app.logging import get_logger
from app.models.config_tables import VerticalPack
from app.models.tracing import ContentGap
from app.schemas.widget import (
    ChatRequest,
    StreamEvent,
    TurnContactAction,
    TurnResult,
)
from app.services import conversations, prompts, retrieval, trace_recorder
from app.services.tenants import ResolvedWidgetTenant
from app.services.widget_sessions import WidgetSession, hash_visitor

router = APIRouter(prefix="/v1", tags=["widget"])

logger = get_logger("app.api.widget")

# Offered when the assistant cannot answer. Derived from the tenant's own configured
# actions so a client controls the destination; a phone-shaped default, because
# "call us" is the one fallback that always works.
DEFAULT_CONTACT_ACTIONS: list[dict[str, str]] = [
    {"id": "call_us", "label": "Call us", "kind": "phone", "value": ""},
]

# Roughly four characters per token. Used only for streamed turns, where the provider
# sends no usage block.
CHARS_PER_TOKEN = 4


@router.post("/widget/stream", dependencies=[Depends(limit_per_ip)])
async def stream_turn(
    request: Request,
    payload: ChatRequest,
    resolved: widget_tenant_dep,
    widget_session: widget_session_dep,
    session: bypass_session_dep,
    settings: settings_dep,
    llm: LLMRouter = llm_router_dep,
) -> StreamingResponse:
    """Run one turn and stream the answer.

    `session` is the same session `widget_tenant_dep` already resolved and narrowed
    to this tenant. FastAPI resolves a dependency callable once per request, so
    declaring it again hands back the identical object instead of opening a second
    transaction; because `resolved` is declared first, the narrowing has already
    happened by the time the writes below run.
    """
    tenant = resolved.tenant
    tenant_settings: dict[str, Any] = tenant.settings or {}
    _check_message_length(payload.message, tenant_settings)

    await _check_session_rate_limit(request, widget_session, resolved, settings)

    # Checked before the provider call: a conversation that cannot be paid for
    # should end in a contact action, not in a surprise on the invoice.
    await conversations.require_budget(session, tenant.id, settings)

    conversation = await conversations.open_conversation(session, tenant, widget_session)
    await conversations.append_message(session, conversation, "user", payload.message)
    history = await conversations.recent_messages(session, conversation)
    # Commit before the provider call, so the question survives an outage.
    await session.commit()

    contact_actions = _contact_actions(tenant_settings)
    pack = await _active_pack(session, tenant.vertical_pack_slug)
    layers = await prompts.load_active_layers(
        session, tenant.id, tenant.vertical_pack_slug
    )

    # The commit above ended the transaction, which ends the tenant scope with it:
    # `app.tenant_id` is a session-level setting, so it does not survive a
    # transaction boundary. Re-establish it before retrieval, which reads rows and
    # then inserts a content gap -- an insert without the scope fails the
    # `content_gap_ins` policy. Doing it here rather than relying on the generator is
    # deliberate: the generator only runs once the response has started, and a failure
    # after headers are sent cannot be turned into a useful error.
    await set_tenant(session, str(tenant.id))

    # Retrieval runs before the provider call, on the question as asked. A question
    # with nothing to answer is the case that matters: the model is told so
    # explicitly instead of being invited to fill the gap from its own weights.
    #
    # The vector clients are optional. Without them the turn still runs, on Postgres
    # full-text alone, which is slower to catch phrasing but never absent.
    passages = await retrieval.search(
        session,
        payload.message,
        tenant_id=str(tenant.id),
        embeddings=getattr(request.app.state, "embeddings", None),
        vectors=getattr(request.app.state, "vectors", None),
    )
    await _record_content_gap(
        session, tenant.id, conversation.id, payload.message, passages
    )

    assembled = prompts.assemble(
        history,
        layers=layers,
        pack_guardrails=prompts.guardrails_from_pack(pack.definition if pack else {}),
        contact_actions=contact_actions,
        has_context=bool(passages),
        context=retrieval.as_context(passages),
    )

    return StreamingResponse(
        _stream_turn(
            llm=llm,
            session=session,
            # Ids, not the ORM rows: the commit below expires every loaded object and
            # ends the transaction, which also drops the SET LOCAL tenant scope. A row
            # touched afterwards would refresh itself under no scope at all and match
            # nothing. The generator re-establishes the scope and reloads.
            conversation_id=conversation.id,
            tenant_id=tenant.id,
            messages=assembled.messages,
            contact_actions=contact_actions,
            tracer=getattr(request.app.state, "tracer", None),
            request_id=getattr(request.state, "request_id", None),
            # Captured now, because the generator runs after the mid-turn commit and
            # the request-scoped objects it would read are already expired.
            user_message=payload.message,
            session_id=str(widget_session.session_id),
            passage_count=len(passages),
            # None until the LangGraph understanding step lands (app.md L46).
            understanding=None,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            # Proxies buffer SSE by default, which turns a stream into one long
            # response that arrives all at once at the end.
            "X-Accel-Buffering": "no",
        },
    )


async def _stream_turn(
    *,
    llm: LLMRouter,
    session: AsyncSession,
    conversation_id: uuid.UUID,
    tenant_id: uuid.UUID,
    messages: Sequence[Message],
    contact_actions: list[dict[str, str]],
    tracer: Tracer | None,
    request_id: str | None,
    user_message: str | None = None,
    session_id: str | None = None,
    passage_count: int = 0,
    understanding: dict[str, Any] | None = None,
) -> AsyncIterator[str]:
    """Yield SSE frames for one turn.

    The generator runs after the endpoint returned, which means after the mid-turn
    commit and therefore after the tenant scope was dropped with that transaction.
    Re-established here, on the connection this session actually holds, before any
    write.
    """
    await set_tenant(session, str(tenant_id))
    conversation = await conversations.find_conversation(session, conversation_id)

    started = time.monotonic()
    parts: list[str] = []
    provider = ""
    model = ""
    first_token_ms: int | None = None
    failure: str | None = None

    try:
        async for chunk in llm.stream(
            messages,
            tier="strong",
            purpose="compose",
            max_tokens=conversations.MAX_ASSISTANT_TOKENS,
        ):
            # Taken from every chunk rather than the first: a failover can switch
            # provider mid-request, and the usage row must name who actually answered.
            provider, model = chunk.provider, chunk.model
            if not chunk.delta:
                continue
            if first_token_ms is None:
                first_token_ms = int((time.monotonic() - started) * 1000)
            parts.append(chunk.delta)
            yield StreamEvent(event="delta", data={"text": chunk.delta}).to_sse()
    except LLMUnavailable as exc:
        logger.warning("llm_unavailable", detail=str(exc), request_id=request_id)
        failure = "assistant_unavailable"
    except Exception:
        # A bug in here must still reach the visitor as something renderable. The
        # traceback goes to the log; the visitor gets the contact path.
        logger.error("turn_failed", exc_info=True, request_id=request_id)
        failure = "turn_failed"

    total_ms = int((time.monotonic() - started) * 1000)

    content = "".join(parts).strip()
    if failure is None and not content:
        # A provider can return an empty answer with a success status. Persisting it
        # would show the visitor their own blank message as a reply.
        failure = "empty_answer"

    if failure is not None or not content:
        reason_message = (
            "I could not reach our assistant just now. Please reach us directly:"
            if failure != "empty_answer"
            else "I was unable to answer that just now. Please reach us directly:"
        )
        if tracer is not None:
            tracer.record(
                Span(
                    name="widget.turn",
                    metadata={"status": failure, "latency_ms": total_ms},
                )
            )
        # A degraded turn is exactly the one worth reviewing later, so it gets a trace
        # row with the failure code rather than only a log line.
        await trace_recorder.record_turn(
            session,
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            session_id=session_id or "unknown",
            user_message=user_message,
            response_content=None,
            provider=provider,
            model=model,
            status="failed",
            latency_ms_total=total_ms,
            latency_ms_first_token=first_token_ms,
            steps=1,
            retrieval_hits=passage_count,
            zero_result=passage_count == 0,
            understanding=understanding,
            error_code=failure,
        )
        await session.commit()
        yield StreamEvent(
            event="contact_actions",
            data={
                "reason": failure,
                "message": reason_message,
                "actions": contact_actions,
            },
        ).to_sse()
        return

    assistant_message = await conversations.append_message(
        session,
        conversation,
        "assistant",
        content,
        meta={
            "streamed": True,
            "estimated_usage": True,
            "fallback_provider": provider != llm.primary.provider,
        },
    )
    usage = await conversations.record_usage(
        session,
        conversation.tenant_id,
        _streamed_result(content, provider, model, total_ms),
        purpose="compose",
        conversation_id=conversation.id,
    )
    await conversations.touch(session, conversation)

    # Same transaction as the assistant message: a committed reply can never exist
    # without the trace that explains what was retrieved and what it cost.
    await trace_recorder.record_turn(
        session,
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        session_id=session_id or "unknown",
        user_message=user_message,
        response_content=content,
        provider=provider,
        model=model,
        status="completed",
        latency_ms_total=total_ms,
        latency_ms_first_token=first_token_ms,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cost_usd=float(usage.cost_usd),
        steps=1 + (1 if passage_count else 0),
        retrieval_hits=passage_count,
        zero_result=passage_count == 0,
        understanding=understanding,
        langfuse_trace_id=tracer.external_trace_id() if tracer is not None else None,
    )
    await session.commit()

    if tracer is not None:
        tracer.record(
            Span(
                name="widget.turn",
                output={"content": content},
                metadata={"provider": provider, "model": model, "ttfb_ms": first_token_ms},
                tokens_out=usage.output_tokens,
                cost_usd=float(usage.cost_usd),
            )
        )

    yield StreamEvent(
        event="done",
        data=TurnResult(
            conversation_id=str(conversation.id),
            message_id=str(assistant_message.id),
            content=content,
            # Always included, not only when the assistant gave up: the widget
            # decides what to offer, and a model that says "we don't have that
            # information" in the same sentence as "call us" is the common case.
            # Offering them unconditionally is simpler for the client than
            # inferring intent from the text.
            contact_actions=[_contact_action(a) for a in contact_actions],
            finish_reason="stop",
        ).model_dump(mode="json"),
    ).to_sse()


def _streamed_result(content: str, provider: str, model: str, latency_ms: int) -> LLMResult:
    """A usage record built from a streamed answer.

    Input tokens are zero because a stream reports nothing about the prompt, and
    guessing at them would inflate the daily budget check with numbers that were
    never measured. Output tokens are derived from characters, which is close enough
    to bill against and far better than no row at all.
    """
    return LLMResult(
        text=content,
        usage=LLMUsage(output_tokens=max(len(content) // CHARS_PER_TOKEN, 1)),
        model=model or "unknown",
        provider=provider or "unknown",
        latency_ms=latency_ms,
    )


def _check_message_length(message: str, tenant_settings: dict[str, Any]) -> None:
    """Enforce the tenant's own message limit.

    Checked server-side because the widget's limit is a courtesy, not a control: the
    value that matters for cost and abuse is whatever the tenant configured.
    """
    limit = int(tenant_settings.get("max_message_chars", 1000))
    if len(message) > limit:
        raise ValidationFailed(f"message is longer than {limit} characters")


async def _check_session_rate_limit(
    request: Request,
    widget_session: WidgetSession,
    resolved: ResolvedWidgetTenant,
    settings: Settings,
) -> None:
    """Per-session cap, on top of the per-IP cap.

    One visitor behind a shared office connection should not spend the whole
    building's budget. Keyed on the signed session id, hashed so the KV store never
    holds a token value.
    """
    limiter = request.app.state.rate_limiter
    fingerprint = hash_visitor(None, str(widget_session.session_id), settings.visitor_hash_salt)
    allowed, _count, retry_after = await limiter.check(
        f"rl:session:{fingerprint}",
        resolved.tenant.rate_limit_per_session_per_min,
    )
    if not allowed:
        RATE_LIMITED_METRIC.labels(scope="session").inc()
        raise RateLimited(
            f"too many messages; retry in {retry_after}s",
            headers={"Retry-After": str(retry_after)},
        )


def _contact_action(action: dict[str, str]) -> TurnContactAction:
    """Normalise one configured action into the published shape."""
    return TurnContactAction(
        id=action["id"],
        label=action["label"],
        kind=action["kind"],  # type: ignore[arg-type]
        value=action["value"],
    )


def _contact_actions(tenant_settings: dict[str, Any]) -> list[dict[str, str]]:
    """The tenant's configured actions, normalised, or a phone-shaped default."""
    configured = tenant_settings.get("actions")
    if not isinstance(configured, list) or not configured:
        return [dict(action) for action in DEFAULT_CONTACT_ACTIONS]
    actions: list[dict[str, str]] = []
    for action in configured:
        if not isinstance(action, dict):
            continue
        actions.append(
            {
                "id": str(action.get("id") or action.get("kind") or "contact"),
                "label": str(action.get("label") or "Contact us"),
                "kind": str(action.get("kind") or "link"),
                "value": str(action.get("value") or ""),
            }
        )
    return actions or [dict(action) for action in DEFAULT_CONTACT_ACTIONS]


async def _active_pack(session: AsyncSession, pack_slug: str) -> VerticalPack | None:
    """The tenant's pack definition, for its guardrails.

    Returns None rather than raising when the pack is missing: a turn without pack
    guardrails is degraded, a turn that 500s because a config row is absent is not.
    """
    result = await session.execute(
        select(VerticalPack).where(VerticalPack.slug == pack_slug)
    )
    return result.scalar_one_or_none()


async def _record_content_gap(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    conversation_id: uuid.UUID,
    query: str,
    passages: list[retrieval.Passage],
    intent: str | None = None,
) -> None:
    """Record a question the tenant's content could not answer.

    This is the product's to-do list. A gap is deduplicated on a hash of the
    normalised question so a visitor asking the same thing forty times produces one
    row with `occurrences = 40`, which is a signal worth acting on. Storing the raw
    question alongside the hash is what makes that row actionable: an admin can read
    what customers are actually asking for.
    """
    if passages:
        return

    normalised = " ".join(query.lower().split())
    query_hash = hashlib.sha256(normalised.encode()).hexdigest()

    existing = await session.execute(
        select(ContentGap).where(
            ContentGap.tenant_id == tenant_id,
            ContentGap.query_hash == query_hash,
        )
    )
    found = existing.scalar_one_or_none()
    now = datetime.now(UTC)
    if found is not None:
        found.occurrences += 1
        found.last_seen_at = now
    else:
        session.add(
            ContentGap(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                conversation_id=conversation_id,
                normalized_query=normalised[:2000],
                query_hash=query_hash,
                intent=intent,
                asked_question=True,
                occurrences=1,
                last_seen_at=now,
            )
        )
    await session.flush()
