"""Chat and Conversation Feature Package.

Contains:
---------
- `models.py`: Database models (`Conversation`, `Message`)
- `schemas.py`: Pydantic request and response schemas
- `repository.py`: Parameter-bound database access via `ChatRepository`
- `service.py`: Domain logic, turn orchestration, and SSE generation via `ChatService`
- `routes.py`: FastAPI endpoints for widget visitors and admin transcripts
"""

from __future__ import annotations

from app.features.chat.models import Conversation, Message
from app.features.chat.repository import ChatRepository
from app.features.chat.routes import router
from app.features.chat.schemas import (
    ChatRequest,
    ConversationResponse,
    MessageResponse,
    StreamEvent,
    TurnContactAction,
    TurnResult,
    TurnResultV2,
    WidgetConfig,
    WidgetConfigResponse,
    WidgetSessionRequest,
    WidgetSessionResponse,
)
from app.features.chat.service import ChatService

__all__ = [
    "Conversation",
    "Message",
    "ChatRepository",
    "ChatService",
    "router",
    "ChatRequest",
    "ConversationResponse",
    "MessageResponse",
    "StreamEvent",
    "TurnContactAction",
    "TurnResult",
    "TurnResultV2",
    "WidgetConfig",
    "WidgetConfigResponse",
    "WidgetSessionRequest",
    "WidgetSessionResponse",
]
