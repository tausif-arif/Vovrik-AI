import time
import uuid
import json
from typing import Any, AsyncIterator

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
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
from app.schemas.widget import (
    ChatRequest,
    StreamEvent,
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
from app.agent.state import MemorySummary

router = APIRouter(prefix="/v1", tags=["widget_v2"])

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
    # A fast model generates a short proactive teaser for the widget
    # Return an initial teaser text to invite the user into the conversation
    # We can use a simple prompt for now.
    sys_msg = f"Generate a short, 1-sentence proactive greeting for a visitor on '{request.page_title}'. Keep it under 15 words."
    from app.llm.base import Message
    
    parts = []
    async for chunk in llm.stream(
        [Message(role="system", content=sys_msg)],
        tier="fast",
        purpose="compose",
        max_tokens=30,
    ):
        if chunk.delta:
            parts.append(chunk.delta)
            
    return TeaserResponse(text="".join(parts).strip())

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
    # Just a placeholder for Slice 1, but we should write to DB if trace_id exists
    return {"status": "ok"}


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
    
    # We load standard conversation history
    # LangGraph expects BaseMessage types
    db_messages = await conversations.recent_messages(session, conversation)
    lc_messages = []
    for msg in db_messages:
        if msg.role == "user":
            lc_messages.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant":
            lc_messages.append(AIMessage(content=msg.content))
            
    await session.commit()
    await set_tenant(session, str(tenant.id))

    # We need to construct the initial state for LangGraph
    # We will just run the graph to 'evaluate' or 'respond' and then stream the final generation here.
    
    config = {
        "configurable": {
            "session": session,
            "tenant_id": str(tenant.id),
            "embeddings": getattr(request.app.state, "embeddings", None),
            "vectors": getattr(request.app.state, "vectors", None),
            "llm": llm,
        }
    }
    
    # Since we want to stream the final response out to the client, we invoke the graph to get the state, 
    # and if the graph just generates the prompts, we stream it ourselves. 
    # Wait, it's easier to just invoke the full graph without the respond node doing generation, 
    # then stream here using the messages built by respond_node.
    
    initial_state = {
        "tenant_id": str(tenant.id),
        "session_id": str(widget_session.session_id),
        "tenant_config": tenant_settings,
        "messages": lc_messages,
        "memory": MemorySummary(), # Ideally loaded from DB
        "tool_results": [],
        "steps_this_turn": 0,
        "zero_results_streak": 0,
    }
    
    return StreamingResponse(
        _stream_graph_turn(
            graph=graph,
            initial_state=initial_state,
            config=config,
            llm=llm,
            session=session,
            conversation_id=conversation.id,
            tenant_id=tenant.id,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
        },
    )


async def _stream_graph_turn(
    *,
    graph,
    initial_state: dict,
    config: dict,
    llm: LLMRouter,
    session: AsyncSession,
    conversation_id: uuid.UUID,
    tenant_id: uuid.UUID,
) -> AsyncIterator[str]:
    await set_tenant(session, str(tenant_id))
    
    yield StreamEvent(event="status", data={"text": "Understanding..."}).to_sse()
    
    # Run the graph synchronously/asynchronously
    # We use astream to get events as they happen
    final_state = None
    async for event in graph.astream(initial_state, config=config):
        for node, state_update in event.items():
            final_state = {**initial_state, **(state_update or {})} # Simplify
            
            if node == "understand":
                # Check what we understood
                und = state_update.get("understanding")
                if und and und.needs_tools:
                    yield StreamEvent(event="status", data={"text": f"Searching {und.intent.primary_intent}..."}).to_sse()
            
            if node == "retrieve":
                tr = state_update.get("tool_results", [])
                for res in tr:
                    if res["tool"] == "search_catalog":
                        cards = [
                            {
                                "id": item["id"],
                                "title": item["name"],
                                "reason": f"Matches your needs.",
                                "price": "Price on request" if item["price_state"] == "on_request" else getattr(item, 'price_min', None) or "Price on request",
                                "availability": item["availability_state"],
                                "image_url": item.get("attributes", {}).get("image_url", "")
                            }
                            for item in res["result"]
                        ]
                        if cards:
                            yield StreamEvent(event="cards", data={"cards": cards}).to_sse()
            
            if node == "evaluate":
                actions = state_update.get("contact_actions")
                if actions:
                    yield StreamEvent(event="contact_actions", data={"actions": actions}).to_sse()

    if not final_state:
        final_state = initial_state
        
    # The final state should have context messages prepared by the respond node
    # But wait, in graph.py we didn't finish the respond_node properly.
    # Let's just generate directly here for Slice 1 using the tool results from the graph.
    
    tenant_config = final_state.get("tenant_config", {})
    business_name = tenant_config.get("business_name", "our business")
    sys_msg = f"""You are an AI assistant for {business_name}.
Role: {tenant_config.get('persona_name', 'Guide')}

CRITICAL RULES:
1. NEVER invent or hallucinate items, prices, services, or facts. You must ONLY suggest items or information provided in the 'Context from database' below. If the context is empty or doesn't have what they want, honestly say you don't have that information and offer a general contact action.
2. DO NOT repeat greetings (e.g., Namaste, Hello) at the start of your message. You have already greeted them.
3. Be warm but extremely concise. Do not generate long text blocks.
4. If you need more information to filter options, ask exactly ONE clarifying question.
5. Match the user's language (e.g., Hinglish if they use it).
"""
    understanding = final_state.get("understanding")
    if understanding and understanding.missing_info:
        sys_msg += f"\n6. IMPORTANT: To help the user, you MUST ask them to clarify: {', '.join(understanding.missing_info)}\n"
    context_msg = "Context from database:\n"
    for tr in final_state.get("tool_results", []):
        context_msg += f"- {tr['tool']}:\n{json.dumps(tr['result'], indent=2)}\n\n"
        
    from app.llm.base import Message
    
    final_messages = [
        Message(role="system", content=sys_msg),
        Message(role="system", content=context_msg),
    ]
    # Add conversation history
    for lc_msg in final_state["messages"]:
        if isinstance(lc_msg, HumanMessage):
            final_messages.append(Message(role="user", content=lc_msg.content))
        elif isinstance(lc_msg, AIMessage):
            final_messages.append(Message(role="assistant", content=lc_msg.content))
            
    yield StreamEvent(event="status", data={"text": "Answering..."}).to_sse()
    
    parts = []
    async for chunk in llm.stream(
        final_messages,
        tier="strong",
        purpose="compose",
        max_tokens=500,
    ):
        if chunk.delta:
            parts.append(chunk.delta)
            yield StreamEvent(event="delta", data={"text": chunk.delta}).to_sse()
            
    content = "".join(parts).strip()
    
    # Save the assistant response
    conversation = await conversations.find_conversation(session, conversation_id)
    await conversations.append_message(session, conversation, "assistant", content)
    
    # Record content gaps so the client dashboard Insights tab can show what users are looking for
    if final_state.get("zero_results_streak", 0) > 0:
        last_msg = next((m for m in reversed(final_state["messages"]) if isinstance(m, HumanMessage)), None)
        if last_msg:
            from app.api.routers.widget_turn import _record_content_gap
            und = final_state.get("understanding")
            intent = und.intent.primary_intent if und and und.intent else None
            await _record_content_gap(session, tenant_id, conversation_id, last_msg.content, [], intent=intent)
            
    await session.commit()
    
    yield StreamEvent(event="done", data={"message_id": str(uuid.uuid4()), "content": content}).to_sse()
