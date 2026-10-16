"""WhatsApp Integration Feature Package."""

from app.features.whatsapp.models import WHATSAPP_CHANNEL, IncomingWhatsAppMessage, WhatsAppDispatchResult
from app.features.whatsapp.repository import WhatsAppRepository
from app.features.whatsapp.routes import admin_whatsapp_router, router
from app.features.whatsapp.schemas import (
    WhatsAppAdminTestSendRequest,
    WhatsAppOutboundRequest,
    WhatsAppOutboundText,
    WhatsAppTenantConfigResponse,
    WhatsAppTenantConfigUpdateRequest,
    WhatsAppWebhookChallenge,
    WhatsAppWebhookPayload,
)
from app.features.whatsapp.service import WhatsAppService

__all__ = [
    "IncomingWhatsAppMessage",
    "WHATSAPP_CHANNEL",
    "WhatsAppAdminTestSendRequest",
    "WhatsAppDispatchResult",
    "WhatsAppOutboundRequest",
    "WhatsAppOutboundText",
    "WhatsAppRepository",
    "WhatsAppService",
    "WhatsAppTenantConfigResponse",
    "WhatsAppTenantConfigUpdateRequest",
    "WhatsAppWebhookChallenge",
    "WhatsAppWebhookPayload",
    "admin_whatsapp_router",
    "router",
]
