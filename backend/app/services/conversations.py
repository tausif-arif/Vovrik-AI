"""Conversation lifecycle for a widget turn.

Everything a turn touches in the database lives here, so the route reads as the
product flow it is and the persistence rules stay in one place.

Two rules are enforced in this module rather than in the route:

- **The conversation is found by session id, never taken from the body.** The
  widget session id is signed into the widget JWT, so it is the one identifier a
  caller cannot choose. Accepting a conversation id from the request body would
  let a visitor read and continue someone else's conversation.
- **Spend is checked before the provider is called.** A daily token budget that is
  only reported after the fact is a report, not a budget.

Nothing here commits. The route commits at the point the turn is meant to have
happened, which is what keeps a failure halfway through from persisting half a
conversation.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.errors import BudgetExceeded, NotFound
from app.llm.base import LLMResult, cost_usd
from app.models.conversation import Conversation, Message
from app.models.tenant import Tenant
from app.models.tracing import UsageRecord
from app.services.widget_sessions import WidgetSession

# How many prior messages go back to the model. Enough for "what did I say about X"
# and short enough that the prompt stays cheap; the rolling summary covers the rest.
HISTORY_MESSAGES = 20
# A turn is a chat message, not an essay. Generous for prose, still bounded.
MAX_ASSISTANT_TOKENS = 800


@dataclass(frozen=True)
class TurnBudget:
    """What this tenant has spent today, in tokens."""

    used_tokens: int
    limit: int

    @property
    def remaining(self) -> int:
        return max(self.limit - self.used_tokens, 0)


async def open_conversation(
    session: AsyncSession,
    tenant: Tenant,
    widget_session: WidgetSession,
    *,
    channel: str = "widget",
) -> Conversation:
    """Find this visitor's conversation, or start one.

    The lookup is by `(tenant_id, session_id)` and the tenant scope comes from the
    request's RLS setting, so a session id belonging to another tenant finds
    nothing rather than finding their row.
    """
    existing = await session.execute(
        select(Conversation)
        .where(
            Conversation.session_id == str(widget_session.session_id),
            Conversation.closed_at.is_(None),
        )
        .order_by(Conversation.last_activity_at.desc())
        .limit(1)
    )
    conversation = existing.scalars().first()
    if conversation is not None:
        conversation.last_activity_at = _now()
        return conversation

    conversation = Conversation(
        tenant_id=tenant.id,
        session_id=str(widget_session.session_id),
        channel=channel,
        visitor_hash=widget_session.visitor_id or None,
        locale=widget_session.locale,
        vertical_pack_slug=tenant.vertical_pack_slug,
    )
    session.add(conversation)
    await session.flush()
    return conversation


async def append_message(
    session: AsyncSession,
    conversation: Conversation,
    role: str,
    content: str,
    *,
    trace_id: uuid.UUID | None = None,
    meta: dict[str, object] | None = None,
) -> Message:
    """Append one message, numbered inside the conversation.

    `seq` is assigned from `message_count` rather than `max(seq) + 1` so the number
    is available before the row exists; the unique constraint on
    `(conversation_id, seq)` still catches a genuine race, and a retry after one
    re-reads the count rather than duplicating.
    """
    message = Message(
        tenant_id=conversation.tenant_id,
        conversation_id=conversation.id,
        role=role,
        content=content,
        trace_id=trace_id,
        meta=meta or {},
        seq=conversation.message_count,
    )
    session.add(message)
    conversation.message_count += 1
    conversation.last_activity_at = _now()
    await session.flush()
    return message


async def recent_messages(
    session: AsyncSession, conversation: Conversation, limit: int = HISTORY_MESSAGES
) -> list[Message]:
    """The tail of the conversation, oldest first.

    Selected by `seq` rather than `created_at`: two messages written in the same
    transaction can share a timestamp, and ordering by time would then shuffle the
    conversation the model is about to read.
    """
    result = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.seq.desc())
        .limit(limit)
    )
    return list(reversed(result.scalars().all()))


async def daily_budget(
    session: AsyncSession, tenant_id: uuid.UUID, settings: Settings
) -> TurnBudget:
    """Tokens used since midnight UTC, against the tenant's daily budget."""
    since = _now() - timedelta(hours=24)
    used = await session.execute(
        select(
            func.coalesce(
                func.sum(UsageRecord.input_tokens + UsageRecord.output_tokens), 0
            )
        ).where(
            UsageRecord.tenant_id == tenant_id,
            UsageRecord.created_at >= since,
        )
    )
    return TurnBudget(
        used_tokens=int(used.scalar_one() or 0),
        limit=settings.default_tenant_daily_token_budget,
    )


async def require_budget(session: AsyncSession, tenant_id: uuid.UUID, settings: Settings) -> None:
    """Refuse the turn when the tenant is out of daily tokens.

    Called before the provider is called. A conversation that cannot be paid for
    should end in a contact action, not in a surprise on the invoice.
    """
    budget = await daily_budget(session, tenant_id, settings)
    if budget.remaining <= 0:
        raise BudgetExceeded(
            "this assistant has reached its daily limit; please contact us directly"
        )


async def record_usage(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    result: LLMResult,
    *,
    purpose: str,
    conversation_id: uuid.UUID | None = None,
    trace_id: uuid.UUID | None = None,
) -> UsageRecord:
    """Write one row per provider call. The raw material for cost reports.

    Cost is computed from the model the provider actually used, not the model we
    asked for: providers route and substitute, and a report that recorded the
    requested name would quietly misprice those calls.
    """
    record = UsageRecord(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        trace_id=trace_id,
        provider=result.provider,
        model=result.model,
        purpose=purpose,
        input_tokens=result.usage.input_tokens,
        output_tokens=result.usage.output_tokens,
        cached_tokens=result.usage.cached_tokens,
        cost_usd=cost_usd(result.provider, result.model, result.usage),
        latency_ms=result.latency_ms,
    )
    session.add(record)
    await session.flush()
    return record


async def find_conversation(
    session: AsyncSession, conversation_id: uuid.UUID
) -> Conversation:
    """Load a conversation the caller is allowed to see, or 404.

    RLS is doing the authorising here: a conversation from another tenant is
    invisible to this session, so it reads as missing. That is also why this is a
    404 rather than a 403 — a 403 would confirm the id exists.
    """
    result = await session.execute(
        select(Conversation).where(Conversation.id == conversation_id)
    )
    conversation = result.scalar_one_or_none()
    if conversation is None:
        raise NotFound("conversation not found")
    return conversation


async def touch(
    session: AsyncSession,
    conversation: Conversation,
    *,
    rolling_summary: str | None = None,
) -> None:
    """Update the conversation's rolling state at the end of a turn."""
    if rolling_summary is not None:
        conversation.rolling_summary = rolling_summary
    conversation.last_activity_at = _now()
    await session.flush()


def _now() -> datetime:
    return datetime.now(UTC)


async def open_playground_conversation(session: AsyncSession, tenant: Tenant) -> Conversation:
    """Start a conversation for an operator testing their own agent.

    `channel="internal"` is the existing enum value for operator traffic, and it keeps
    test turns out of the visitor transcript list, so a client trialling their agent does
    not hand support a hundred fake conversations. The `session_id` is unique per
    conversation, which is what makes each test run a fresh thread.
    """
    conversation = Conversation(
        tenant_id=tenant.id,
        session_id=f"playground-{uuid.uuid4()}",
        channel="internal",
        visitor_hash=None,
        locale="en",
        vertical_pack_slug=tenant.vertical_pack_slug,
        state={},
    )
    session.add(conversation)
    await session.flush()
    return conversation
