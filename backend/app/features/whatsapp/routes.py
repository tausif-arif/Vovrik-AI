"""HTTP API routes for Meta WhatsApp Cloud API webhooks and developer testing.

Endpoints:
----------
1. GET /api/v1/integrations/whatsapp/webhook:
   - Meta verification challenge handshake.
   - Responds with `hub.challenge` as plain text when `hub.verify_token` matches.
2. POST /api/v1/integrations/whatsapp/webhook:
   - Event listener for incoming customer messages.
   - Validates HMAC-SHA256 signature, triggers the agent loop, and dispatches replies.
3. POST /api/v1/integrations/whatsapp/test-send:
   - Developer endpoint to test outbound WhatsApp messaging to a specific phone number.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import bypass_session_dep, settings_dep
from app.config import Settings
from app.features.whatsapp.schemas import WhatsAppWebhookPayload
from app.features.whatsapp.service import WhatsAppService
from app.logging import get_logger

logger = get_logger("app.features.whatsapp.routes")

router = APIRouter(prefix="/api/v1/integrations/whatsapp", tags=["WhatsApp Integration"])


# -----------------------------------------------------------------------------
# 1. Verification Handshake (GET /webhook)
# -----------------------------------------------------------------------------

@router.get("/webhook", response_class=PlainTextResponse)
async def verify_whatsapp_webhook(
    mode: Annotated[str, Query(alias="hub.mode")],
    verify_token: Annotated[str, Query(alias="hub.verify_token")],
    challenge: Annotated[str, Query(alias="hub.challenge")],
    settings: settings_dep,
) -> Response:
    """Meta Webhook Challenge Verification.

    Meta calls this endpoint with GET when you configure the Callback URL in the
    Meta App Dashboard. Responds with `hub.challenge` if verify_token matches.
    """
    service = WhatsAppService(session=None, settings=settings)
    validated_challenge = service.verify_handshake(
        mode=mode,
        verify_token=verify_token,
        challenge=challenge,
    )
    return PlainTextResponse(content=validated_challenge, status_code=200)


# -----------------------------------------------------------------------------
# 2. Incoming Message Handler (POST /webhook)
# -----------------------------------------------------------------------------

@router.post("/webhook")
async def handle_whatsapp_webhook(
    request: Request,
    payload: WhatsAppWebhookPayload,
    session: bypass_session_dep,
    settings: settings_dep,
    x_hub_signature_256: Annotated[str | None, Header(alias="X-Hub-Signature-256")] = None,
) -> dict[str, str]:
    """Meta Webhook Event Listener.

    Receives incoming WhatsApp messages from customers, runs the AI agent
    pipeline, and dispatches the response back to the customer's phone.
    """
    service = WhatsAppService(session, settings)

    # Cryptographic signature verification if app secret is configured
    raw_body = await request.body()
    if not service.verify_signature(raw_body, x_hub_signature_256):
        logger.warning("whatsapp_webhook_signature_rejected")
        raise HTTPException(status_code=403, detail="Invalid X-Hub-Signature-256 signature")

    # Extract customer messages (ignoring statuses/receipts)
    messages = service.parse_webhook_messages(payload)
    if not messages:
        return {"status": "ignored_no_user_messages"}

    # Process messages sequentially through the agent
    for msg in messages:
        try:
            result = await service.process_incoming_message(msg, app_state=request.app.state)
            logger.info(
                "whatsapp_message_processed",
                extra={
                    "phone": msg.customer_phone,
                    "delivered": result.delivered,
                    "status_code": result.status_code,
                },
            )
        except Exception:
            logger.error("whatsapp_message_processing_failed", exc_info=True, extra={"phone": msg.customer_phone})

    # Meta requires a prompt 200 OK acknowledgment
    return {"status": "ok"}


# -----------------------------------------------------------------------------
# 3. Developer Test Endpoint (POST /test-send)
# -----------------------------------------------------------------------------

class WhatsAppTestSendRequest(BaseModel):
    to_phone: str = Field(
        ...,
        description="Recipient WhatsApp phone number with country code (e.g. 919876543210)",
        examples=["919876543210"],
    )
    message: str = Field(
        default="Hello from Smart Agent AI!",
        description="Test text message body (used when use_template is false)",
    )
    use_template: bool = Field(
        default=False,
        description="If true, sends Meta's official pre-approved 'hello_world' template message.",
    )
    phone_number_id: str | None = Field(
        default=None,
        description="Optional Meta Phone Number ID override. Leave null to use META_PHONE_NUMBER_ID from .env",
    )


@router.post("/test-send")
async def test_send_whatsapp_message(
    body: WhatsAppTestSendRequest,
    settings: settings_dep,
) -> dict[str, Any]:
    """Developer testing endpoint to trigger a direct WhatsApp message to a phone."""
    # Sanitize phone_number_id: ignore Swagger's default "string" placeholder
    phone_id = body.phone_number_id
    if not phone_id or phone_id.strip().lower() in ("", "string", "none", "null"):
        phone_id = settings.meta_phone_number_id
    else:
        phone_id = phone_id.strip()

    # Sanitize destination phone: strip non-digits and prevent "string" placeholder
    raw_to = (body.to_phone or "").strip()
    clean_to = "".join(c for c in raw_to if c.isdigit())
    if raw_to.lower() == "string" or len(clean_to) < 7:
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid 'to_phone'. Please provide your actual phone number with country code "
                "(e.g. '919876543210'). Do not leave it as 'string'."
            ),
        )

    if not phone_id:
        raise HTTPException(
            status_code=400,
            detail="No META_PHONE_NUMBER_ID configured in .env or provided in request body.",
        )

    access_token = settings.meta_access_token
    if not access_token:
        raise HTTPException(
            status_code=400,
            detail="No META_ACCESS_TOKEN configured in your .env.",
        )

    service = WhatsAppService(session=None, settings=settings)
    success, error_detail = await service.send_whatsapp_message(
        phone_number_id=phone_id,
        to_phone=clean_to,
        text_body=body.message if not body.use_template else None,
        template_name="hello_world" if body.use_template else None,
        access_token=access_token,
    )

    if not success:
        raise HTTPException(
            status_code=502,
            detail=f"Meta Graph API error: {error_detail}",
        )

    return {
        "status": "delivered",
        "to": clean_to,
        "phone_number_id": phone_id,
        "type": "template" if body.use_template else "text",
    }

