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

from app.api.deps import admin_session_dep, bypass_session_dep, claims_dep, settings_dep
from app.config import Settings
from app.features.whatsapp.schemas import (
    WhatsAppAdminTestSendRequest,
    WhatsAppEmbeddedSignupRequest,
    WhatsAppMetaAppInfoResponse,
    WhatsAppTenantConfigResponse,
    WhatsAppTenantConfigUpdateRequest,
    WhatsAppWebhookPayload,
)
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

    # Log delivery status events from Meta (sent, delivered, read, failed)
    for entry in payload.entry:
        for change in entry.changes:
            for st in change.value.statuses:
                logger.info(
                    "whatsapp_delivery_status_update",
                    extra={
                        "status": st.status,
                        "recipient": st.recipient_id,
                        "errors": st.errors,
                    },
                )

    # Extract customer messages (ignoring pure statuses/receipts)
    messages = service.parse_webhook_messages(payload)
    if not messages:
        return {"status": "ok", "detail": "receipt_or_status_processed"}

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
    success, error_detail, meta_data = await service.send_whatsapp_message(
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

    meta_msg_id = None
    wa_id = clean_to
    if meta_data:
        messages = meta_data.get("messages", [])
        if messages:
            meta_msg_id = messages[0].get("id")
        contacts = meta_data.get("contacts", [])
        if contacts:
            wa_id = contacts[0].get("wa_id", clean_to)

    return {
        "status": "accepted_by_meta",
        "message_id": meta_msg_id,
        "wa_id": wa_id,
        "to": clean_to,
        "phone_number_id": phone_id,
        "type": "template" if body.use_template else "text",
    }


# -----------------------------------------------------------------------------
# 4. Client Admin Operations Endpoints (/v1/admin/integrations/whatsapp)
# -----------------------------------------------------------------------------

admin_whatsapp_router = APIRouter(prefix="/v1/admin/integrations/whatsapp", tags=["WhatsApp Admin"])


@admin_whatsapp_router.get("", response_model=WhatsAppTenantConfigResponse)
async def get_tenant_whatsapp_settings(
    request: Request,
    session: admin_session_dep,
    claims: claims_dep,
    settings: settings_dep,
) -> WhatsAppTenantConfigResponse:
    """Fetch active workspace WhatsApp integration state."""
    service = WhatsAppService(session, settings)
    base_url = str(request.base_url)
    return await service.get_tenant_whatsapp_config(claims.tenant_id, base_url)


@admin_whatsapp_router.put("", response_model=WhatsAppTenantConfigResponse)
async def update_tenant_whatsapp_settings(
    payload: WhatsAppTenantConfigUpdateRequest,
    request: Request,
    session: admin_session_dep,
    claims: claims_dep,
    settings: settings_dep,
) -> WhatsAppTenantConfigResponse:
    """Save or update tenant's WhatsApp credentials."""
    service = WhatsAppService(session, settings)
    base_url = str(request.base_url)
    updated = await service.update_tenant_whatsapp_config(claims.tenant_id, payload, base_url)
    await session.commit()
    return updated


@admin_whatsapp_router.post("/disconnect")
async def disconnect_tenant_whatsapp_channel(
    session: admin_session_dep,
    claims: claims_dep,
    settings: settings_dep,
) -> dict[str, str]:
    """Disconnect and disable WhatsApp replies for this tenant."""
    service = WhatsAppService(session, settings)
    await service.disconnect_tenant_whatsapp(claims.tenant_id)
    await session.commit()
    return {"status": "disconnected"}


@admin_whatsapp_router.get("/meta-app-info", response_model=WhatsAppMetaAppInfoResponse)
async def get_whatsapp_meta_app_info(
    settings: settings_dep,
) -> WhatsAppMetaAppInfoResponse:
    """Return Meta App ID and platform connection availability for front-end SDK."""
    service = WhatsAppService(None, settings)
    return service.get_meta_app_info()


@admin_whatsapp_router.post("/quick-connect", response_model=WhatsAppTenantConfigResponse)
async def quick_connect_tenant_whatsapp(
    request: Request,
    session: admin_session_dep,
    claims: claims_dep,
    settings: settings_dep,
) -> WhatsAppTenantConfigResponse:
    """One-click connection using the platform's verified WhatsApp business number."""
    service = WhatsAppService(session, settings)
    base_url = str(request.base_url)
    res = await service.quick_connect_tenant_whatsapp(claims.tenant_id, base_url)
    await session.commit()
    return res


@admin_whatsapp_router.post("/embedded-signup", response_model=WhatsAppTenantConfigResponse)
async def process_tenant_embedded_signup(
    payload: WhatsAppEmbeddedSignupRequest,
    request: Request,
    session: admin_session_dep,
    claims: claims_dep,
    settings: settings_dep,
) -> WhatsAppTenantConfigResponse:
    """Complete Meta Embedded Signup without asking the user for manual API keys."""
    service = WhatsAppService(session, settings)
    base_url = str(request.base_url)
    res = await service.process_embedded_signup(claims.tenant_id, payload, base_url)
    await session.commit()
    return res


@admin_whatsapp_router.post("/test-send")
async def admin_test_send_whatsapp_message(
    payload: WhatsAppAdminTestSendRequest,
    session: admin_session_dep,
    claims: claims_dep,
    settings: settings_dep,
) -> dict[str, Any]:
    """Send test message from tenant's configured WhatsApp credentials."""
    service = WhatsAppService(session, settings)
    if service.repo is None:
        raise HTTPException(status_code=500, detail="Database session not available")

    tenant = await service.repo.get_tenant_by_id(claims.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant workspace not found")

    wa_cfg = (tenant.settings or {}).get("whatsapp", {})
    phone_id = wa_cfg.get("phone_number_id") or settings.meta_phone_number_id
    is_platform_number = bool(
        settings
        and (
            phone_id == settings.meta_phone_number_id
            or wa_cfg.get("use_platform_default", False)
        )
    )
    if is_platform_number and settings.meta_access_token:
        token = settings.meta_access_token
    else:
        token = wa_cfg.get("access_token") or settings.meta_access_token

    if not phone_id:
        raise HTTPException(
            status_code=400,
            detail="Meta Phone Number ID must be configured in your WhatsApp settings before testing.",
        )

    if not token:
        raise HTTPException(
            status_code=400,
            detail="Meta Access Token must be configured in your WhatsApp settings before testing.",
        )

    clean_to = "".join(c for c in payload.to_phone if c.isdigit())
    if len(clean_to) < 7:
        raise HTTPException(
            status_code=400,
            detail="Invalid recipient phone number. Please include the country code (e.g. 919876543210).",
        )

    success, error_detail, meta_data = await service.send_whatsapp_message(
        phone_number_id=phone_id,
        to_phone=clean_to,
        text_body=payload.message if not payload.use_template else None,
        template_name="hello_world" if payload.use_template else None,
        access_token=token,
    )

    if not success:
        raise HTTPException(
            status_code=502,
            detail=f"Meta Graph API error: {error_detail}",
        )

    meta_msg_id = None
    wa_id = clean_to
    if meta_data:
        messages = meta_data.get("messages", [])
        if messages:
            meta_msg_id = messages[0].get("id")
        contacts = meta_data.get("contacts", [])
        if contacts:
            wa_id = contacts[0].get("wa_id", clean_to)

    return {
        "status": "accepted_by_meta",
        "message_id": meta_msg_id,
        "wa_id": wa_id,
        "to": clean_to,
        "type": "template" if payload.use_template else "text",
    }


