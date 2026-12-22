"""FastAPI route definitions for chat, conversation management, and widget gateways.

Endpoints:
----------
Public Widget Visitor Endpoints:
- POST /v1/widget/session (exchange widget key for signed session JWT)
- GET  /v1/widget/config (branding, quick-actions, and greetings)
- POST /v1/widget/stream (LangGraph streaming conversation turn)
- POST /v1/widget/turn (Alias for streaming turn)

Admin Conversation Transcripts:
- GET  /v1/admin/conversations (list visitor conversations)
- GET  /v1/admin/conversations/{conversation_id}/messages (view full message transcript)
- POST /v1/admin/conversations/{conversation_id}/close (archive/close conversation)
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import StreamingResponse

from app.api.deps import (
    admin_session_dep as admin_session,
    bypass_session_dep,
    claims_dep,
    limit_per_ip,
    llm_router_dep,
    settings_dep,
    widget_session_dep,
    widget_tenant_dep,
)
from app.config import Settings
from app.features.chat.schemas import (
    ChatRequest,
    ConversationResponse,
    MessageResponse,
    PlaygroundRequest,
    TeaserRequest,
    TeaserResponse,
    WidgetConfigResponse,
    WidgetSessionRequest,
    WidgetSessionResponse,
)
from app.features.chat.service import ChatService
from app.llm.router import LLMRouter
from app.services.tenants import ResolvedWidgetTenant
from app.services.widget_sessions import WidgetSession

router = APIRouter(tags=["chat"])


# -----------------------------------------------------------------------------
# Public Widget Visitor Endpoints
# -----------------------------------------------------------------------------

@router.post(
    "/v1/widget/session",
    response_model=WidgetSessionResponse,
    dependencies=[Depends(limit_per_ip)],
)
async def create_session(
    request: Request,
    response: Response,
    payload: WidgetSessionRequest,
    resolved: widget_tenant_dep,
    settings: settings_dep,
    session: bypass_session_dep,
) -> WidgetSessionResponse:
    """Exchange a public widget key for a scoped session JWT.
    
    No database write happens here. The session is signed statelessly so
    the exchange remains lightweight on page load.
    """
    service = ChatService(session)
    return await service.create_widget_session(
        request=request,
        response=response,
        tenant=resolved.tenant,
        settings=settings,
    )


@router.get("/v1/widget/config", response_model=WidgetConfigResponse)
async def get_widget_config(
    resolved: widget_tenant_dep,
    widget_session: widget_session_dep,
    session: bypass_session_dep,
) -> WidgetConfigResponse:
    """Retrieve branding, chips, and actions for the booted widget."""
    service = ChatService(session)
    return service.get_widget_config(resolved.tenant)


@router.post("/v1/widget/teaser", response_model=TeaserResponse, dependencies=[Depends(limit_per_ip)])
@router.post("/v1/teaser", response_model=TeaserResponse, dependencies=[Depends(limit_per_ip)])
async def get_teaser(
    payload: TeaserRequest,
    resolved: widget_tenant_dep,
    widget_session: widget_session_dep,
    session: bypass_session_dep,
) -> TeaserResponse:
    """Return a page-aware proactive greeting teaser from tenant config."""
    service = ChatService(session)
    return service.build_teaser(resolved.tenant, payload)


@router.post("/v1/widget/stream", dependencies=[Depends(limit_per_ip)])
@router.post("/v1/widget/turn", dependencies=[Depends(limit_per_ip)])
async def stream_turn(
    request: Request,
    payload: ChatRequest,
    resolved: widget_tenant_dep,
    widget_session: widget_session_dep,
    session: bypass_session_dep,
    settings: settings_dep,
    llm: llm_router_dep,
) -> StreamingResponse:
    """Execute a conversational turn and stream SSE frames to the browser widget."""
    service = ChatService(session)
    stream_generator = await service.stream_turn(
        request=request,
        payload=payload,
        resolved=resolved,
        widget_session=widget_session,
        settings=settings,
        llm=llm,
    )
    return StreamingResponse(
        stream_generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "Content-Encoding": "none",
            "X-Accel-Buffering": "no",
        },
    )


# -----------------------------------------------------------------------------
# Admin Conversation Endpoints
# -----------------------------------------------------------------------------

@router.get("/v1/admin/conversations", response_model=list[ConversationResponse])
@router.get("/admin/conversations", response_model=list[ConversationResponse])
async def list_conversations(
    session: admin_session,
    claims: claims_dep,
    include_internal: Annotated[bool, Query(description="Include internal playground turns")] = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ConversationResponse]:
    """List recent visitor conversations for the tenant's admin dashboard."""
    service = ChatService(session)
    return list(
        await service.list_conversations(
            claims.tenant_id,
            include_internal=include_internal,
            limit=limit,
            offset=offset,
        )
    )


@router.get(
    "/v1/admin/conversations/{conversation_id}/messages",
    response_model=list[MessageResponse],
)
@router.get(
    "/admin/conversations/{conversation_id}/messages",
    response_model=list[MessageResponse],
)
async def list_messages(
    conversation_id: uuid.UUID,
    session: admin_session,
    claims: claims_dep,
) -> list[MessageResponse]:
    """Retrieve full message transcript for a specific conversation."""
    service = ChatService(session)
    return list(await service.list_messages(claims.tenant_id, conversation_id))


@router.post("/v1/admin/conversations/{conversation_id}/close")
@router.post("/admin/conversations/{conversation_id}/close")
async def close_conversation(
    conversation_id: uuid.UUID,
    session: admin_session,
    claims: claims_dep,
) -> dict[str, str]:
    """Close and archive an active conversation."""
    service = ChatService(session)
    await service.close_conversation(claims.tenant_id, conversation_id)
    return {"status": "ok"}


@router.post("/v1/admin/playground/stream")
@router.post("/admin/playground/stream")
async def playground_stream(
    payload: PlaygroundRequest,
    request: Request,
    session: admin_session,
    claims: claims_dep,
    llm: llm_router_dep,
) -> StreamingResponse:
    """Run one agent turn as operator within playground simulator against the caller's tenant."""
    service = ChatService(session)
    stream_generator = await service.stream_playground_turn(
        request=request,
        payload=payload,
        tenant_id=claims.tenant_id,
        llm=llm,
    )
    return StreamingResponse(
        stream_generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "Content-Encoding": "none",
            "X-Accel-Buffering": "no",
        },
    )
