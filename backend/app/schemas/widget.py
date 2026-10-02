"""Request and response models for the widget API.

Kept separate from the SQLAlchemy models on purpose. The database schema is an
internal detail that can change freely; these shapes are the published contract
that `scripts/generate_types.py` turns into frontend types. Handing a model
instance straight to FastAPI would silently expose every column and make the
schema and the contract the same thing, which is how breaking changes ship.

Every response model here is constructed explicitly from ORM rows. Field names
match the types in `docs/08-api-surface.md`.
"""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.tenant import Tenant


class VisitorInfo(BaseModel):
    model_config = ConfigDict(extra="ignore")

    locale: str | None = Field(default=None, max_length=8)
    timezone: str | None = Field(default=None, max_length=64)
    referrer: str | None = Field(default=None, max_length=2048)


class WidgetSessionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    visitor: VisitorInfo | None = None


class Chip(BaseModel):
    id: str = Field(max_length=64)
    label: str = Field(max_length=120)
    kind: Literal["suggestion", "action", "item"] = "suggestion"


class FeedbackConfig(BaseModel):
    tags: list[str] = Field(default_factory=list)


class WidgetConfig(BaseModel):
    branding: dict[str, Any] = Field(default_factory=dict)
    greeting: str = ""
    chips: list[Chip] = Field(default_factory=list)
    actions: list[dict[str, Any]] = Field(default_factory=list)
    privacy_notice_url: str | None = None
    retention_notice: str = ""
    feedback: FeedbackConfig = Field(default_factory=FeedbackConfig)


class WidgetConfigResponse(BaseModel):
    widget: WidgetConfig


class TenantPublic(BaseModel):
    name: str
    locale: str
    timezone: str


class RateLimitsPublic(BaseModel):
    per_ip_per_min: int
    per_session_per_min: int
    max_message_chars: int


class WidgetSessionResponse(BaseModel):
    """Built by the gateway from tenant settings, never returned raw.

    Only the fields a browser needs are exposed. Quotas, budgets and kill-switch
    state stay server-side: publishing them would tell a visitor exactly how
    close they are to a limit, which is an invitation to probe.
    """

    session_token: str
    expires_in: int
    tenant: TenantPublic
    widget: WidgetConfig
    rate_limits: RateLimitsPublic


def widget_config_from_tenant(tenant: Tenant) -> WidgetConfig:
    """Read the widget presentation out of `tenant.settings`.

    `settings` is a JSONB column holding pack defaults merged with tenant
    overrides, so this stays readable and every field has a fallback: a tenant
    that has configured nothing still gets a working widget.
    """
    settings = tenant.settings or {}
    branding = settings.get("branding") or {}
    chips = [
        Chip(
            id=str(chip.get("id", index)),
            label=str(chip.get("label", "")),
            kind=chip.get("kind", "suggestion"),
        )
        for index, chip in enumerate(settings.get("chips") or [])
        if isinstance(chip, dict) and chip.get("label")
    ]
    return WidgetConfig(
        branding=branding,
        greeting=settings.get("greeting") or "Hi! How can I help you today?",
        chips=chips,
        actions=settings.get("actions") or [],
        privacy_notice_url=settings.get("privacy_notice_url"),
        retention_notice=settings.get("retention_notice")
        or "This conversation is stored so we can improve our answers.",
        feedback=FeedbackConfig(tags=settings.get("feedback_tags") or []),
    )


def widget_session_response(
    session_token: str,
    expires_in: int,
    tenant: Tenant,
) -> WidgetSessionResponse:
    return WidgetSessionResponse(
        session_token=session_token,
        expires_in=expires_in,
        tenant=TenantPublic(
            name=tenant.name,
            locale=tenant.default_locale,
            timezone=tenant.timezone,
        ),
        widget=widget_config_from_tenant(tenant),
        rate_limits=RateLimitsPublic(
            per_ip_per_min=tenant.rate_limit_per_ip_per_min,
            per_session_per_min=tenant.rate_limit_per_session_per_min,
            # Not on the tenant row; it is a platform-wide setting applied by the
            # gateway so the client can disable the send button rather than
            # letting the user type a message that will be rejected.
            max_message_chars=int((tenant.settings or {}).get("max_message_chars", 1000)),
        ),
    )


class ChatRequest(BaseModel):
    """One visitor message.

    No conversation id. The widget session token identifies the conversation, so
    accepting one from the client would let a visitor name a conversation that is
    not theirs.
    """

    model_config = ConfigDict(extra="ignore")

    message: str = Field(min_length=1, max_length=4000)


class TurnContactAction(BaseModel):
    """What the widget should offer when the assistant could not answer."""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(max_length=64)
    label: str = Field(max_length=120)
    kind: Literal["phone", "email", "form", "link"] = "link"
    value: str = Field(default="", max_length=2048)


class TurnResult(BaseModel):
    """The completed turn, sent as the final SSE event.

    Sent in full as well as streamed so the widget has something to render and to
    retry from if a connection drops mid-answer.
    """

    model_config = ConfigDict(extra="ignore")

    conversation_id: str
    message_id: str
    content: str
    contact_actions: list[TurnContactAction] = Field(default_factory=list)
    finish_reason: str | None = None


class StreamEvent(BaseModel):
    """One server-sent event.

    `event` is the discriminator the widget switches on. A single `data` field with
    a JSON union is the alternative, and it pushes the type switch onto every
    client instead of letting the transport carry it.
    """

    model_config = ConfigDict(extra="ignore")

    event: Literal["status", "delta", "done", "cards", "contact_actions", "error"]
    data: dict[str, Any] = Field(default_factory=dict)

    def to_sse(self) -> str:
        # Only `data` is serialised: the SSE `event:` line already carries the type,
        # and repeating it inside the JSON gives a client two sources that can
        # disagree.
        return f"event: {self.event}\ndata: {self.data and _json(self.data)}\n\n"


def _json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
