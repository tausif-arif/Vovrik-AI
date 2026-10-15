"""WhatsApp Integration Feature Package."""

from app.features.whatsapp.models import WHATSAPP_CHANNEL, IncomingWhatsAppMessage, WhatsAppDispatchResult
from app.features.whatsapp.repository import WhatsAppRepository
from app.features.whatsapp.routes import router
from app.features.whatsapp.schemas import (
    WhatsAppOutboundRequest,
    WhatsAppOutboundText,
    WhatsAppWebhookChallenge,
    WhatsAppWebhookPayload,
)
from app.features.whatsapp.service import WhatsAppService

__all__ = [
    "IncomingWhatsAppMessage",
    "WHATSAPP_CHANNEL",
    "WhatsAppDispatchResult",
    "WhatsAppOutboundRequest",
    "WhatsAppOutboundText",
    "WhatsAppRepository",
    "WhatsAppService",
    "WhatsAppWebhookChallenge",
    "WhatsAppWebhookPayload",
    "router",
]
