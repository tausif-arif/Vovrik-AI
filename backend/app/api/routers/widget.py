"""Widget-facing endpoints.

The only routes a customer website touches. Everything here is reached with a
widget key and then a session token, and everything is tenant-scoped.

`/stream` (the agent turn) is added in P1, once the graph exists. The gateway
session and config endpoints are here because they are what the widget needs to
boot, and they are what proves the key path, the RLS path and the rate limiter
work end to end.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import (
    limit_per_ip,
    settings_dep,
    widget_session_dep,
    widget_tenant_dep,
)
from app.schemas.widget import (
    WidgetConfigResponse,
    WidgetSessionRequest,
    WidgetSessionResponse,
    widget_config_from_tenant,
    widget_session_response,
)
from app.services.widget_sessions import (
    create_widget_token,
    hash_visitor,
    new_session_id,
)

router = APIRouter(prefix="/v1", tags=["widget"])


@router.post(
    "/widget/session",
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
    """Exchange a widget key for a session token.

    No write happens here. The widget calls this on every page load, so the
    exchange stays read-only; conversation state starts on the first message.
    """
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

    # Browser-visible session id, so a reload can resume the same conversation
    # without a round trip to look it up.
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


@router.get("/widget/config", response_model=WidgetConfigResponse)
async def get_widget_config(
    resolved: widget_tenant_dep,
    widget_session: widget_session_dep,
) -> WidgetConfigResponse:
    """Tenant configuration for the booted widget.

    `widget_session_dep` is required and now also verifies that the session token
    belongs to the same tenant as the widget key.
    """
    return WidgetConfigResponse(widget=widget_config_from_tenant(resolved.tenant))
