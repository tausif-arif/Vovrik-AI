"""Domain models and value objects for the WhatsApp integration feature."""

from __future__ import annotations

from dataclasses import dataclass


WHATSAPP_CHANNEL = "whatsapp"
META_GRAPH_API_VERSION = "v20.0"
META_GRAPH_API_BASE_URL = f"https://graph.facebook.com/{META_GRAPH_API_VERSION}"


@dataclass(frozen=True)
class IncomingWhatsAppMessage:
    """Normalized domain representation of a customer's WhatsApp message."""
    customer_phone: str
    message_text: str
    phone_number_id: str
    message_id: str
    customer_name: str | None = None


@dataclass(frozen=True)
class WhatsAppDispatchResult:
    """Result of processing and replying to a WhatsApp customer turn."""
    customer_phone: str
    reply_text: str
    delivered: bool
    status_code: int = 200
    error_detail: str | None = None
