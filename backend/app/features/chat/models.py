"""Chat and Conversation Database Models.

Entities:
---------
1. Conversation:
   - Root conversational session between a visitor and the tenant's AI agent.
   - Tied to `session_id` signed in the widget token.
   - Holds rolling summary, extracted slots (`state`), locale, message count, and timestamps.
2. Message:
   - Ordered turns inside a conversation (`role`: user, assistant, system, tool).
   - Sequenced strictly by integer `seq` to prevent clock skew ordering issues.
   - Stores metadata (`meta`) and Langfuse `trace_id` for quality observability.
"""

from __future__ import annotations

from app.models.conversation import Conversation, Message

__all__ = [
    "Conversation",
    "Message",
]
