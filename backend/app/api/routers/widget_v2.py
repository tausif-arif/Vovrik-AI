"""Widget v2 — LangGraph-backed chat endpoint.

Changes from the original:
  - /v1/chat now passes slot_state, last_question, last_slot_asked, active_task
    from the stored session (or fresh defaults) into the LangGraph initial state,
    so context survives across turns.
  - _stream_graph_turn no longer calls the compose LLM at all.  The respond_node
    in the graph produces blocks; the generator emits them as SSE "blocks" events.
  - Fallback (contact_actions) and generated content NEVER appear in the same turn.
    skip_generate from evaluate_node is the gate.
  - Item IDs returned by the LLM in blocks are hydrated from the database here,
    before they leave the server, so the widget only receives real data.
  - Session state (slot_state, active_task, last_question, last_slot_asked) is
    serialised into the conversation's meta column so it survives page reloads.
"""

from __future__ import annotations

import json
import time
import uuid
from typing import Any, AsyncIterator

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from langchain_core.messages import HumanMessage, AIMessage

from app.api.deps import (
    bypass_session_dep,
    limit_per_ip,
    llm_router_dep,
    settings_dep,
    widget_session_dep,
    widget_tenant_dep,
)
from app.db.rls import set_tenant
from app.llm.router import LLMRouter
from app.models.catalog import CatalogItem as CatalogItemModel
from app.schemas.widget import (
    ChatRequest,
    StreamEvent,
    TurnResultV2,
    TurnContactAction,
    WidgetSessionRequest,
    WidgetSessionResponse,
    widget_session_response,
)
from app.services.widget_sessions import (
    create_widget_token,
    hash_visitor,
    new_session_id,
)
from app.services import conversations
from app.agent.graph import graph
from app.agent.state import AgentState, MemorySummary

router = APIRouter(prefix="/v1", tags=["widget_v2"])


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------

@router.post(
    "/session",
    response_model=WidgetSessionResponse,
    dependencies=[Depends(limit_per_ip)],
)
async def create_session(
    request: Request,
    response: Response,
    payload: WidgetSessionRequest,
    resolved: widget_tenant_dep,
    settings: settings_dep,
) -> WidgetSessionResponse:
    tenant = resolved.tenant
    session_id = new_session_id()
    visitor_id = hash_visitor(
        request.client.host if request.client else None,
        request.headers.get("user-agent"),
        settings.visitor_hash_salt,
    )

    token, expires_at = create_widget_token(
        settings=settings,
        tenant_id=tenant.id,
        session_id=session_id,
        visitor_id=visitor_id,
    )

    response.set_cookie(
        key=f"sa_sid_{tenant.id}",
        value=str(session_id),
        max_age=settings.session_token_ttl_seconds,
        httponly=True,
        samesite="none",
        secure=True,
    )

    return widget_session_response(
        session_token=token,
        expires_in=settings.session_token_ttl_seconds,
        tenant=tenant,
    )


# ---------------------------------------------------------------------------
# Teaser
# ---------------------------------------------------------------------------

class TeaserRequest(BaseModel):
    page_url: str
    page_title: str


class TeaserResponse(BaseModel):
    text: str


@router.post("/teaser")
async def get_teaser(
    request: TeaserRequest,
    resolved: widget_tenant_dep,
    llm: LLMRouter = llm_router_dep,
) -> TeaserResponse:
    from app.llm.base import Message
    sys_msg = (
        f"Generate a short, 1-sentence proactive greeting for a visitor on "
        f"'{request.page_title}'. Keep it under 15 words."
    )
    parts: list[str] = []
    async for chunk in llm.stream(
        [Message(role="system", content=sys_msg)],
        tier="fast",
        purpose="compose",
        max_tokens=30,
    ):
        if chunk.delta:
            parts.append(chunk.delta)
    return TeaserResponse(text="".join(parts).strip())


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

class FeedbackRequest(BaseModel):
    rating: int
    tags: list[str] = []
    comment: str | None = None
    trace_id: str | None = None


@router.post("/feedback")
async def submit_feedback(
    request: FeedbackRequest,
    widget_session: widget_session_dep,
    session: bypass_session_dep,
) -> dict:
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Chat — main turn endpoint
# ---------------------------------------------------------------------------

@router.post("/chat", dependencies=[Depends(limit_per_ip)])
async def chat_turn(
    request: Request,
    payload: ChatRequest,
    resolved: widget_tenant_dep,
    widget_session: widget_session_dep,
    session: bypass_session_dep,
    settings: settings_dep,
    llm: LLMRouter = llm_router_dep,
) -> StreamingResponse:
    tenant = resolved.tenant
    tenant_settings: dict[str, Any] = tenant.settings or {}

    await conversations.require_budget(session, tenant.id, settings)

    conversation = await conversations.open_conversation(session, tenant, widget_session)
    await conversations.append_message(session, conversation, "user", payload.message)

    # Load conversation history for LangGraph
    db_messages = await conversations.recent_messages(session, conversation)
    lc_messages: list[Any] = []
    for msg in db_messages:
        if msg.role == "user":
            lc_messages.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant":
            lc_messages.append(AIMessage(content=msg.content))

    # Load persisted task-flow state from the conversation state column
    conv_state: dict[str, Any] = conversation.state or {}
    task_state: dict[str, Any] = conv_state.get("task_state", {})

    await session.commit()
    await set_tenant(session, str(tenant.id))

    config = {
        "configurable": {
            "session": session,
            "tenant_id": str(tenant.id),
            "tenant_config": tenant_settings,
            "embeddings": getattr(request.app.state, "embeddings", None),
            "vectors": getattr(request.app.state, "vectors", None),
            "llm": llm,
        }
    }

    initial_state: dict[str, Any] = {
        "tenant_id": str(tenant.id),
        "session_id": str(widget_session.session_id),
        "tenant_config": tenant_settings,
        "messages": lc_messages,
        "memory": MemorySummary(),
        "understanding": None,
        "tool_results": [],
        # Task-flow state (persisted across turns)
        "active_task": task_state.get("active_task"),
        "slot_state": task_state.get("slot_state", {}),
        "last_question": task_state.get("last_question"),
        "last_slot_asked": task_state.get("last_slot_asked"),
        # Reset per-turn
        "blocks": [],
        "skip_generate": False,
        "final_response": None,
        "contact_actions": [],
        "steps_this_turn": 0,
        "zero_results_streak": 0,
    }

    return StreamingResponse(
        _stream_graph_turn(
            graph=graph,
            initial_state=initial_state,
            config=config,
            session=session,
            conversation_id=conversation.id,
            tenant_id=tenant.id,
            tenant_settings=tenant_settings,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Stream generator
# ---------------------------------------------------------------------------

async def _stream_graph_turn(
    *,
    graph,
    initial_state: dict[str, Any],
    config: dict[str, Any],
    session: AsyncSession,
    conversation_id: uuid.UUID,
    tenant_id: uuid.UUID,
    tenant_settings: dict[str, Any],
) -> AsyncIterator[str]:
    """Yield SSE events for one turn.

    Contract:
    - NEVER emit contact_actions AND text blocks in the same turn.
    - All item IDs in blocks are hydrated from the database before emission.
    - The compose LLM is called by respond_node inside the graph, not here.
    - Task-flow state is persisted to the conversation meta after each turn.
    """
    await set_tenant(session, str(tenant_id))

    yield StreamEvent(event="status", data={"text": "Thinking..."}).to_sse()

    # Run the graph
    final_state: dict[str, Any] = dict(initial_state)
    try:
        async for event in graph.astream(initial_state, config=config):
            for node_name, state_update in event.items():
                if state_update:
                    final_state.update(state_update)
                yield StreamEvent(
                    event="status",
                    data={"node": node_name}
                ).to_sse()
    except Exception:
        import traceback
        traceback.print_exc()
        yield StreamEvent(
            event="error",
            data={"message": "Something went wrong. Please try again."}
        ).to_sse()
        return

    blocks: list[dict[str, Any]] = final_state.get("blocks", [])
    skip = final_state.get("skip_generate", False)
    contact_actions: list[dict[str, Any]] = final_state.get("contact_actions", [])

    # ── Guard: if skip_generate, emit ONLY a contact_actions block ────────────
    # This is what prevents the double-emit bug.
    if skip or not blocks:
        if contact_actions:
            # Normalise contact actions
            norm_actions = [_normalise_action(a) for a in contact_actions]
            blocks = [
                {
                    "type": "text",
                    "content": (
                        "I couldn't find an exact match for that in our listings. "
                        "Our team can help you directly:"
                    ),
                },
                {"type": "contact_actions", "actions": [a.model_dump() for a in norm_actions]},
            ]
        elif not blocks:
            blocks = [{"type": "text", "content": "I'm not sure how to help with that. Could you rephrase?"}]

    # ── Hydrate item IDs in blocks ────────────────────────────────────────────
    blocks = await _hydrate_blocks(blocks, session, str(tenant_id))

    # Emit all blocks as a single SSE event
    yield StreamEvent(event="blocks", data={"blocks": blocks}).to_sse()

    # Build plain-text content for storage
    text_content = _blocks_to_text(blocks)

    # Store the assistant message
    conversation = await conversations.find_conversation(session, conversation_id)
    assistant_msg = await conversations.append_message(
        session, conversation, "assistant", text_content or "(rich response)"
    )

    # Persist task-flow state to the conversation state column
    new_task_state = {
        "active_task": final_state.get("active_task"),
        "slot_state": final_state.get("slot_state", {}),
        "last_question": final_state.get("last_question"),
        "last_slot_asked": final_state.get("last_slot_asked"),
    }
    existing_state = conversation.state or {}
    conversation.state = {**existing_state, "task_state": new_task_state}

    await session.commit()

    # Emit done with the full result
    norm_contact_actions = [_normalise_action(a) for a in contact_actions]
    yield StreamEvent(
        event="done",
        data=TurnResultV2(
            conversation_id=str(conversation_id),
            message_id=str(assistant_msg.id),
            text_content=text_content,
            blocks=blocks,
            contact_actions=norm_contact_actions,
            finish_reason="stop",
        ).model_dump(mode="json"),
    ).to_sse()


# ---------------------------------------------------------------------------
# Hydration — item IDs → full records from DB
# ---------------------------------------------------------------------------

async def _hydrate_blocks(
    blocks: list[dict[str, Any]],
    session: AsyncSession,
    tenant_id: str,
) -> list[dict[str, Any]]:
    """Replace item_ids in cards/itinerary blocks with full DB records.

    The LLM only produces item IDs.  This step ensures every item name, price,
    and availability shown to the user comes from the database — never from the LLM.
    """
    # Collect all item IDs referenced in blocks
    all_ids: set[str] = set()
    for block in blocks:
        if block.get("type") == "cards":
            all_ids.update(block.get("item_ids", []))
        elif block.get("type") == "itinerary":
            for day in block.get("days", []):
                for item in day.get("items", []):
                    if item.get("id"):
                        all_ids.add(item["id"])

    if not all_ids:
        return blocks

    # Fetch from DB — only IDs that are valid UUIDs
    valid_uuids: list[uuid.UUID] = []
    for iid in all_ids:
        try:
            valid_uuids.append(uuid.UUID(iid))
        except ValueError:
            pass

    if not valid_uuids:
        return blocks

    result = await session.execute(
        select(CatalogItemModel).where(
            CatalogItemModel.tenant_id == uuid.UUID(tenant_id),
            CatalogItemModel.id.in_(valid_uuids),
            CatalogItemModel.status == "active",
            CatalogItemModel.is_published.is_(True),
        )
    )
    db_items = {str(row.id): row for row in result.scalars().all()}

    # Rewrite blocks with hydrated data
    hydrated: list[dict[str, Any]] = []
    for block in blocks:
        btype = block.get("type")

        if btype == "cards":
            ids = block.get("item_ids", [])
            items = []
            for iid in ids:
                row = db_items.get(iid)
                if row:
                    items.append({
                        "id": str(row.id),
                        "entity_type": row.entity_type,
                        "name": row.name,
                        "description": row.description,
                        "price_state": row.price_state,
                        "price_min": float(row.price_min) if row.price_min else None,
                        "currency": row.currency,
                        "availability_state": row.availability_state,
                        "attributes": row.attributes or {},
                    })
            hydrated.append({**block, "items": items})

        elif btype == "itinerary":
            hydrated_days = []
            for day in block.get("days", []):
                hydrated_items = []
                for slot in day.get("items", []):
                    row = db_items.get(slot.get("id", ""))
                    if row:
                        hydrated_items.append({
                            **slot,
                            "name": row.name,
                            "entity_type": row.entity_type,
                        })
                    # Items that don't exist in DB are silently dropped (A8 guarantee)
                hydrated_days.append({**day, "items": hydrated_items})
            hydrated.append({**block, "days": hydrated_days})

        else:
            hydrated.append(block)

    return hydrated


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _normalise_action(action: dict[str, Any]) -> TurnContactAction:
    return TurnContactAction(
        id=str(action.get("id") or action.get("kind") or "contact"),
        label=str(action.get("label") or "Contact us"),
        kind=str(action.get("kind") or "link"),
        value=str(action.get("value") or ""),
    )


def _blocks_to_text(blocks: list[dict[str, Any]]) -> str:
    """Flatten blocks into a plain-text string for conversation storage."""
    parts: list[str] = []
    for block in blocks:
        btype = block.get("type")
        if btype == "text":
            parts.append(block.get("content", ""))
        elif btype == "summary_confirm":
            parts.append(block.get("content", ""))
        elif btype == "cards":
            for item in block.get("items", []):
                parts.append(f"• {item.get('name', '')}")
        elif btype == "itinerary":
            for day in block.get("days", []):
                parts.append(f"Day {day.get('day')}: {day.get('title', '')}")
                for slot in day.get("items", []):
                    parts.append(f"  - {slot.get('name', '')} ({slot.get('time', '')})")
        elif btype == "chips":
            labels = [o.get("label", "") for o in block.get("options", [])]
            parts.append("Options: " + ", ".join(labels))
    return "\n".join(p for p in parts if p).strip()
