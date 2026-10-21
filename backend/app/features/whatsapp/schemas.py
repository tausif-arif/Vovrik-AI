"""Pydantic schemas for WhatsApp Cloud API webhooks and outbound messaging.

Standard:
---------
- All incoming payloads adhere strictly to Meta's WhatsApp Cloud API v20.0 Webhook specification.
- Outbound message schemas format text and interactive messages for Meta Graph API.
"""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


# -----------------------------------------------------------------------------
# 1. Webhook Verification Handshake (GET /webhook)
# -----------------------------------------------------------------------------

class WhatsAppWebhookChallenge(BaseModel):
    """Query parameters sent by Meta when verifying the webhook callback URL."""
    model_config = ConfigDict(populate_by_name=True)

    mode: str = Field(..., alias="hub.mode", description="Expected to be 'subscribe'")
    verify_token: str = Field(..., alias="hub.verify_token", description="Token to verify against server secret")
    challenge: str = Field(..., alias="hub.challenge", description="Challenge integer/string to echo back")


# -----------------------------------------------------------------------------
# 2. Incoming Webhook Payloads (POST /webhook)
# -----------------------------------------------------------------------------

class WhatsAppTextMessage(BaseModel):
    """Text content inside a user message."""
    body: str


class WhatsAppMessageItem(BaseModel):
    """Single message item sent by a customer."""
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    id: str = Field(..., description="Unique WhatsApp message ID (wamid.HBgM...)")
    from_: str = Field(..., alias="from", description="Customer's phone number with country code")
    timestamp: str = Field(..., description="Unix timestamp of when message was sent")
    type: Literal["text", "image", "document", "audio", "video", "interactive", "button", "location", "contacts", "unsupported"] = "text"
    text: WhatsAppTextMessage | None = None


class WhatsAppContactProfile(BaseModel):
    """Customer profile info provided by WhatsApp."""
    name: str | None = None


class WhatsAppContact(BaseModel):
    """Contact metadata in the webhook change value."""
    wa_id: str
    profile: WhatsAppContactProfile | None = None


class WhatsAppMetadata(BaseModel):
    """Business recipient phone metadata."""
    display_phone_number: str | None = None
    phone_number_id: str = Field(..., description="Meta business phone number ID receiving the message")


class WhatsAppStatusItem(BaseModel):
    """Delivery, sent, or read receipt (ignored by agent loop)."""
    model_config = ConfigDict(extra="ignore")

    id: str
    status: Literal["sent", "delivered", "read", "failed"]
    timestamp: str
    recipient_id: str
    errors: list[dict[str, Any]] = Field(default_factory=list)



class WhatsAppValue(BaseModel):
    """Inner payload inside a change event."""
    model_config = ConfigDict(extra="ignore")

    messaging_product: str | None = "whatsapp"
    metadata: WhatsAppMetadata | None = None
    contacts: list[WhatsAppContact] = Field(default_factory=list)
    messages: list[WhatsAppMessageItem] = Field(default_factory=list)
    statuses: list[WhatsAppStatusItem] = Field(default_factory=list)


class WhatsAppChange(BaseModel):
    """Individual change record inside an entry."""
    field: str = "messages"
    value: WhatsAppValue


class WhatsAppEntry(BaseModel):
    """Entry wrapper in the Meta webhook."""
    id: str
    changes: list[WhatsAppChange] = Field(default_factory=list)


class WhatsAppWebhookPayload(BaseModel):
    """Root JSON object sent by Meta to the webhook URL."""
    model_config = ConfigDict(extra="ignore")

    object: str = "whatsapp_business_account"
    entry: list[WhatsAppEntry] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# 3. Outbound Message Schemas (Sent to Meta Graph API)
# -----------------------------------------------------------------------------

class WhatsAppOutboundText(BaseModel):
    """Text body payload for Meta Graph API outbound message."""
    preview_url: bool = False
    body: str


class WhatsAppTemplateLanguage(BaseModel):
    """Language code configuration for Meta templates."""
    code: str = "en_US"


class WhatsAppTemplateRequest(BaseModel):
    """Pre-approved Meta template structure (e.g. hello_world)."""
    name: str = "hello_world"
    language: WhatsAppTemplateLanguage = Field(default_factory=WhatsAppTemplateLanguage)


class WhatsAppOutboundRequest(BaseModel):
    """Payload sent to POST https://graph.facebook.com/v20.0/{phone_number_id}/messages"""
    messaging_product: str = "whatsapp"
    to: str = Field(..., description="Destination customer phone number")
    type: Literal["text", "template"] = "text"
    text: WhatsAppOutboundText | None = None
    template: WhatsAppTemplateRequest | None = None



class WhatsAppSendResult(BaseModel):
    """Response returned by Meta Graph API after sending a message."""
    model_config = ConfigDict(extra="ignore")

    messaging_product: str = "whatsapp"
    contacts: list[dict[str, Any]] = Field(default_factory=list)
    messages: list[dict[str, Any]] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# 4. Client Admin Configuration Schemas
# -----------------------------------------------------------------------------

class WhatsAppTenantConfigResponse(BaseModel):
    """Client-facing configuration status for the tenant's WhatsApp channel."""
    is_connected: bool = Field(..., description="Whether WhatsApp integration is configured and ready")
    is_enabled: bool = Field(default=True, description="Whether the AI agent actively replies on WhatsApp")
    phone_number_id: str | None = Field(default=None, description="Meta Phone Number ID")
    business_phone_number: str | None = Field(default=None, description="Display/human-readable business phone number")
    verified_name: str | None = Field(default=None, description="Verified business name in Meta")
    quality_rating: str | None = Field(default=None, description="Meta phone number quality rating (GREEN, YELLOW, RED)")
    has_access_token: bool = Field(default=False, description="Whether a valid Meta access token is saved")
    access_token_preview: str | None = Field(default=None, description="Masked token preview (e.g. EAAB...39f)")
    webhook_url: str = Field(..., description="Webhook callback URL to configure in Meta Developer Portal")
    verify_token: str = Field(..., description="Verify token to enter in Meta Developer Portal")


class WhatsAppTenantConfigUpdateRequest(BaseModel):
    """Payload sent by client admin to save WhatsApp integration credentials."""
    phone_number_id: str = Field(..., description="Meta Phone Number ID from Meta Developer Dashboard")
    access_token: str | None = Field(default=None, description="Permanent System User or Temporary Meta Access Token")
    business_phone_number: str | None = Field(default=None, description="Optional business phone display number")
    is_enabled: bool = Field(default=True, description="Enable or disable AI replies on WhatsApp")


class WhatsAppAdminTestSendRequest(BaseModel):
    """Test message request dispatched from client admin."""
    to_phone: str = Field(..., description="Destination recipient phone with country code")
    use_template: bool = Field(default=False, description="Send Meta's pre-approved hello_world template")
    message: str = Field(default="Hello from Smart Agent AI!", description="Custom text message if not template")


class WhatsAppEmbeddedSignupRequest(BaseModel):
    """Payload received from Meta Embedded Signup popup or callback."""
    code: str | None = Field(default=None, description="OAuth authorization code from FB.login")
    access_token: str | None = Field(default=None, description="Direct user access token if provided")
    phone_number_id: str | None = Field(default=None, description="Registered Meta Phone Number ID")
    waba_id: str | None = Field(default=None, description="WhatsApp Business Account ID")
    business_phone_number: str | None = Field(default=None, description="Business display phone number")


class WhatsAppMetaAppInfoResponse(BaseModel):
    """Public Meta App ID and status for the frontend Embedded Signup button."""
    app_id: str | None = Field(default=None, description="Meta App ID for FB.login Embedded Signup SDK")
    config_id: str | None = Field(default=None, description="Configuration ID for WhatsApp Embedded Signup")
    has_platform_default: bool = Field(default=False, description="Whether platform default WhatsApp credentials exist")
    platform_phone_number: str | None = Field(default=None, description="Platform default business phone number if any")


