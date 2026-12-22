"""Pydantic request and response schemas for the chat and conversation domain."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.tenant import Tenant


# -----------------------------------------------------------------------------
# Widget Gateway & Session Schemas
# -----------------------------------------------------------------------------

class VisitorInfo(BaseModel):
    """Client device telemetry sent on widget initialization."""

    model_config = ConfigDict(extra="ignore")

    locale: str | None = Field(default=None, max_length=8)
    timezone: str | None = Field(default=None, max_length=64)
    referrer: str | None = Field(default=None, max_length=2048)


class WidgetSessionRequest(BaseModel):
    """Payload to exchange a widget public key for a scoped session JWT."""

    model_config = ConfigDict(extra="ignore")

    visitor: VisitorInfo | None = None


class Chip(BaseModel):
    """Quick-action button suggested to the visitor."""

    id: str = Field(max_length=64)
    label: str = Field(max_length=120)
    kind: Literal["suggestion", "action", "item"] = "suggestion"


class FeedbackConfig(BaseModel):
    """Configuration for post-chat feedback collection."""

    tags: list[str] = Field(default_factory=list)


class WidgetConfig(BaseModel):
    """Branding, greetings, and interaction rules for the public chat widget."""

    branding: dict[str, Any] = Field(default_factory=dict)
    greeting: str = ""
    chips: list[Chip] = Field(default_factory=list)
    actions: list[dict[str, Any]] = Field(default_factory=list)
    privacy_notice_url: str | None = None
    retention_notice: str = ""
    feedback: FeedbackConfig = Field(default_factory=FeedbackConfig)


class WidgetConfigResponse(BaseModel):
    """Envelope wrapping widget presentation configuration."""

    widget: WidgetConfig


class TenantPublic(BaseModel):
    """Public tenant profile visible to website visitors."""

    name: str
    locale: str
    timezone: str


class RateLimitsPublic(BaseModel):
    """Public rate limit ceilings communicated to the widget."""

    per_ip_per_min: int
    per_session_per_min: int
    max_message_chars: int


class WidgetSessionResponse(BaseModel):
    """Session credentials and initial widget settings returned to the browser."""

    session_token: str
    expires_in: int
    tenant: TenantPublic
    widget: WidgetConfig
    rate_limits: RateLimitsPublic


# -----------------------------------------------------------------------------
# Chat Turn & SSE Streaming Schemas
# -----------------------------------------------------------------------------

class ChatRequest(BaseModel):
    """One inbound message sent by a visitor."""

    model_config = ConfigDict(extra="ignore")

    message: str = Field(min_length=1, max_length=4000)
    offering_context: dict[str, Any] | None = None
    product_context: dict[str, Any] | None = None
    service_context: dict[str, Any] | None = None
    page_context: dict[str, Any] | None = None


class PlaygroundRequest(BaseModel):
    """Payload to run a test agent turn inside the admin playground simulator."""

    model_config = ConfigDict(extra="ignore")

    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None
    offering_context: dict[str, Any] | None = None
    product_context: dict[str, Any] | None = None
    card_context: dict[str, Any] | None = None
    page_context: dict[str, Any] | None = None


class TeaserRequest(BaseModel):
    """Payload for generating a page-aware proactive teaser message."""

    model_config = ConfigDict(extra="ignore")

    page_url: str | None = Field(default=None, max_length=2048)
    page_title: str | None = Field(default=None, max_length=512)
    section: str | None = Field(default=None, max_length=256)
    heading: str | None = Field(default=None, max_length=512)


class TeaserResponse(BaseModel):
    """Proactive greeting bubble text for the widget."""

    text: str


class TurnContactAction(BaseModel):
    """Action button offered when the assistant escalates to human staff."""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(max_length=64)
    label: str = Field(max_length=120)
    kind: Literal["phone", "email", "form", "link", "whatsapp"] = "link"
    value: str = Field(default="", max_length=2048)


class TurnResult(BaseModel):
    """Complete turn payload emitted at the end of a streaming turn."""

    model_config = ConfigDict(extra="ignore")

    conversation_id: str
    message_id: str
    content: str
    contact_actions: list[TurnContactAction] = Field(default_factory=list)
    finish_reason: str | None = None


class TurnResultV2(BaseModel):
    """The completed turn for the v2 (LangGraph) endpoint with typed blocks."""

    model_config = ConfigDict(extra="ignore")

    conversation_id: str
    message_id: str
    trace_id: str | None = None
    text_content: str
    blocks: list[dict[str, Any]] = Field(default_factory=list)
    contact_actions: list[TurnContactAction] = Field(default_factory=list)
    finish_reason: str | None = None


class StreamEvent(BaseModel):
    """A Server-Sent Event (SSE) frame emitted during a turn."""

    model_config = ConfigDict(extra="ignore")

    event: Literal["status", "delta", "done", "cards", "contact_actions", "error", "blocks"]
    data: dict[str, Any] = Field(default_factory=dict)

    def to_sse(self) -> str:
        """Format the event into standard SSE text format: `event: ...\\ndata: ...\\n\\n`."""
        payload_str = json.dumps(self.data, ensure_ascii=False, separators=(",", ":"))
        return f"event: {self.event}\ndata: {payload_str}\n\n"


# -----------------------------------------------------------------------------
# Admin Conversation & Message Schemas
# -----------------------------------------------------------------------------

class ConversationResponse(BaseModel):
    """Admin dashboard view of an archived or ongoing visitor conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    visitor: str | None = None
    session_id: str | None = None
    channel: str
    visitor_hash: str | None = None
    locale: str | None = None
    state: dict[str, Any] = Field(default_factory=dict)
    feedback_state: str = "none"
    messages: int = 0
    message_count: int = 0
    last_activity_at: datetime | None = None
    created_at: datetime


class MessageResponse(BaseModel):
    """Admin dashboard view of a single turn message."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    role: str
    content: str
    seq: int
    created_at: datetime


# -----------------------------------------------------------------------------
# Config Helpers
# -----------------------------------------------------------------------------

def build_widget_config(tenant: Tenant) -> WidgetConfig:
    """Extract and validate widget presentation config from tenant JSONB settings."""
    settings = tenant.settings or {}
    branding = dict(settings.get("branding") or {})
    if not branding.get("primary_color") and settings.get("brand_color"):
        branding["primary_color"] = settings.get("brand_color")
    raw_chips = settings.get("chips") or []

    chips = [
        Chip(
            id=str(c.get("id", i)),
            label=str(c.get("label", "")),
            kind=c.get("kind", "suggestion"),
        )
        for i, c in enumerate(raw_chips)
        if isinstance(c, dict) and c.get("label")
    ]

    actions = [
        a for a in settings.get("actions", [])
        if isinstance(a, dict) and a.get("label") and a.get("value")
    ]

    return WidgetConfig(
        branding=branding,
        greeting=settings.get("greeting", "Hello! How can I help you today?"),
        chips=chips,
        actions=actions,
        privacy_notice_url=settings.get("privacy_notice_url"),
        retention_notice=settings.get("retention_notice", ""),
    )


def build_widget_session_response(
    session_token: str,
    expires_in: int,
    tenant: Tenant,
) -> WidgetSessionResponse:
    """Build the session payload returned to the widget on boot."""
    return WidgetSessionResponse(
        session_token=session_token,
        expires_in=expires_in,
        tenant=TenantPublic(
            name=tenant.name,
            locale=tenant.default_locale,
            timezone=tenant.timezone,
        ),
        widget=build_widget_config(tenant),
        rate_limits=RateLimitsPublic(
            per_ip_per_min=tenant.rate_limit_per_ip_per_min,
            per_session_per_min=tenant.rate_limit_per_session_per_min,
            max_message_chars=int((tenant.settings or {}).get("max_message_chars", 1000)),
        ),
    )
