"""Database access repository for conversations and messages.

Encapsulates all database statements for the chat domain.
Every query is parameter-bound, scoped to the tenant, and written in clear SQLAlchemy statements.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.catalog import CatalogItem
from app.models.conversation import Conversation, Message


class ChatRepository:
    """Manages database persistence for visitor conversations and turn messages."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # -------------------------------------------------------------------------
    # Conversation Queries & Lifecycle
    # -------------------------------------------------------------------------

    async def get_or_create_conversation(
        self,
        tenant_id: uuid.UUID,
        session_id: str,
        channel: str = "widget",
        visitor_hash: str | None = None,
        locale: str = "en",
        vertical_pack_slug: str = "sales",
    ) -> Conversation:
        """Find an active conversation by signed session_id or initialize a new one."""
        stmt = (
            select(Conversation)
            .where(
                Conversation.tenant_id == tenant_id,
                Conversation.session_id == session_id,
                Conversation.closed_at.is_(None),
            )
            .order_by(Conversation.last_activity_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        conversation = result.scalar_one_or_none()

        if conversation is not None:
            conversation.last_activity_at = datetime.now(UTC)
            await self.session.flush()
            return conversation

        conversation = Conversation(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            session_id=session_id,
            channel=channel,
            visitor_hash=visitor_hash,
            locale=locale,
            vertical_pack_slug=vertical_pack_slug,
            state={},
            message_count=0,
            feedback_state="none",
            last_activity_at=datetime.now(UTC),
        )
        self.session.add(conversation)
        await self.session.flush()
        return conversation

    async def create_playground_conversation(
        self,
        tenant_id: uuid.UUID,
        locale: str = "en",
        vertical_pack_slug: str = "sales",
    ) -> Conversation:
        """Create a synthetic conversation for operator playground testing.
        
        Uses channel='internal' so that testing turns never pollute visitor analytics or inbox.
        """
        conversation_id = uuid.uuid4()
        conversation = Conversation(
            id=conversation_id,
            tenant_id=tenant_id,
            session_id=f"playground-{conversation_id}",
            channel="internal",
            visitor_hash=None,
            locale=locale,
            vertical_pack_slug=vertical_pack_slug,
            state={},
            message_count=0,
            feedback_state="none",
            last_activity_at=datetime.now(UTC),
        )
        self.session.add(conversation)
        await self.session.flush()
        return conversation

    async def get_conversation(
        self, tenant_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Conversation | None:
        """Fetch a conversation by ID, scoped to the tenant."""
        stmt = select(Conversation).where(
            Conversation.tenant_id == tenant_id,
            Conversation.id == conversation_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_conversation_by_session(
        self, tenant_id: uuid.UUID, session_id: str
    ) -> Conversation | None:
        """Fetch an active conversation by session_id."""
        stmt = select(Conversation).where(
            Conversation.tenant_id == tenant_id,
            Conversation.session_id == session_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_conversations(
        self,
        tenant_id: uuid.UUID,
        include_internal: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> Sequence[Conversation]:
        """Fetch visitor conversations ordered by most recent activity first."""
        stmt = select(Conversation).where(Conversation.tenant_id == tenant_id)
        if not include_internal:
            stmt = stmt.where(Conversation.channel != "internal")

        stmt = (
            stmt.order_by(Conversation.last_activity_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def count_conversations(
        self, tenant_id: uuid.UUID, include_internal: bool = False
    ) -> int:
        """Count total conversations recorded for the tenant."""
        stmt = select(func.count(Conversation.id)).where(Conversation.tenant_id == tenant_id)
        if not include_internal:
            stmt = stmt.where(Conversation.channel != "internal")
        result = await self.session.execute(stmt)
        return result.scalar_one() or 0

    async def close_conversation(
        self, tenant_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> None:
        """Mark a conversation as closed."""
        conv = await self.get_conversation(tenant_id, conversation_id)
        if conv is not None:
            conv.closed_at = datetime.now(UTC)
            await self.session.flush()

    # -------------------------------------------------------------------------
    # Message Queries & Mutations
    # -------------------------------------------------------------------------

    async def append_message(
        self,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        meta: dict[str, Any] | None = None,
        trace_id: uuid.UUID | None = None,
    ) -> Message:
        """Append an ordered turn message to a conversation.
        
        Sequenced by integer `seq` to maintain strict chronological order regardless of clock jitter.
        """
        conv = await self.get_conversation(tenant_id, conversation_id)
        seq = conv.message_count if conv else 0

        message = Message(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            role=role,
            content=content,
            meta=meta or {},
            trace_id=trace_id,
            seq=seq,
        )
        self.session.add(message)

        if conv is not None:
            conv.message_count += 1
            conv.last_activity_at = datetime.now(UTC)

        await self.session.flush()
        return message

    async def get_recent_messages(
        self, tenant_id: uuid.UUID, conversation_id: uuid.UUID, limit: int = 20
    ) -> list[Message]:
        """Fetch the most recent messages for LLM context, ordered chronologically (oldest first)."""
        stmt = (
            select(Message)
            .where(
                Message.tenant_id == tenant_id,
                Message.conversation_id == conversation_id,
            )
            .order_by(Message.seq.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        messages = list(result.scalars().all())
        messages.reverse()
        return messages

    async def list_conversation_messages(
        self, tenant_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Sequence[Message]:
        """Fetch all messages belonging to a conversation, ordered chronologically."""
        stmt = (
            select(Message)
            .where(
                Message.tenant_id == tenant_id,
                Message.conversation_id == conversation_id,
            )
            .order_by(Message.seq.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_catalog_items_for_hydration(
        self, tenant_id: uuid.UUID, item_ids: Sequence[uuid.UUID]
    ) -> dict[str, CatalogItem]:
        """Fetch active catalog items by ID for block hydration without N+1 queries."""
        if not item_ids:
            return {}

        stmt = select(CatalogItem).where(
            CatalogItem.tenant_id == tenant_id,
            CatalogItem.id.in_(item_ids),
            CatalogItem.status == "active",
            CatalogItem.is_published.is_(True),
        )
        result = await self.session.execute(stmt)
        return {str(item.id): item for item in result.scalars().all()}
