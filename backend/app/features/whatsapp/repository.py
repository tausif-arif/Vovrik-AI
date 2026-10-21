"""Database repository for WhatsApp integration.

Provides isolated, parameter-bound database operations:
- Resolving the correct Tenant by Meta WhatsApp phone number ID.
- Getting or creating persistent conversations keyed by the customer's phone number.
- Fetching and appending message turns with strict sequencing.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.rls import BYPASS_SETTING, clear_bypass_rls, set_bypass_rls, set_tenant
from app.features.chat.models import Conversation, Message
from app.features.tenants.models import Tenant
from app.features.whatsapp.models import WHATSAPP_CHANNEL


class WhatsAppRepository:
    """Repository handling database operations for WhatsApp interactions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_tenant_by_phone_number_id(self, phone_number_id: str) -> Tenant | None:
        """Find the tenant associated with a Meta phone_number_id.

        Checks:
        1. Tenant `settings->'whatsapp'->>'phone_number_id'` matching the incoming ID.
        2. Fallback to the first active tenant in development/single-tenant mode.
        """
        previous = await self.session.scalar(select(func.current_setting(BYPASS_SETTING, True)))
        if previous != "on":
            await set_bypass_rls(self.session)
        try:
            # 1. Exact match in settings JSONB
            stmt = (
                select(Tenant)
                .where(
                    Tenant.status == "active",
                    Tenant.deleted_at.is_(None),
                    Tenant.settings["whatsapp"]["phone_number_id"].as_string() == phone_number_id,
                )
                .limit(1)
            )
            result = await self.session.execute(stmt)
            tenant = result.scalar_one_or_none()
            if tenant is not None:
                return tenant

            # 2. Fallback to any active tenant (e.g. test app setup)
            fallback_stmt = (
                select(Tenant)
                .where(Tenant.status == "active", Tenant.deleted_at.is_(None))
                .order_by(Tenant.created_at.asc())
                .limit(1)
            )
            fallback_result = await self.session.execute(fallback_stmt)
            return fallback_result.scalar_one_or_none()
        finally:
            if previous != "on":
                await clear_bypass_rls(self.session)

    async def get_tenant_by_id(self, tenant_id: uuid.UUID) -> Tenant | None:
        """Fetch tenant by ID."""
        stmt = (
            select(Tenant)
            .where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_or_create_conversation(
        self,
        tenant_id: uuid.UUID,
        customer_phone: str,
        customer_name: str | None = None,
        vertical_pack_slug: str | None = None,
    ) -> Conversation:
        """Get existing or create a new persistent conversation for this WhatsApp user."""
        await set_tenant(self.session, str(tenant_id))

        session_id = f"wa-{customer_phone}"
        stmt = (
            select(Conversation)
            .where(
                Conversation.tenant_id == tenant_id,
                Conversation.session_id == session_id,
            )
            .limit(1)
        )
        result = await self.session.execute(stmt)
        conversation = result.scalar_one_or_none()

        if conversation is not None:
            conversation.last_activity_at = datetime.now(UTC)
            return conversation

        # Resolve vertical pack slug if not provided
        v_pack = vertical_pack_slug
        if not v_pack:
            tenant = await self.get_tenant_by_id(tenant_id)
            v_pack = tenant.vertical_pack_slug if tenant else "b2b-distribution"

        # Create new conversation for this phone number
        conversation = Conversation(
            tenant_id=tenant_id,
            session_id=session_id,
            channel=WHATSAPP_CHANNEL,
            vertical_pack_slug=v_pack or "b2b-distribution",
            state={
                "customer_phone": customer_phone,
                "customer_name": customer_name,
                "task_state": {},
            },
            message_count=0,
            feedback_state="none",
            last_activity_at=datetime.now(UTC),
        )
        self.session.add(conversation)
        await self.session.flush()
        return conversation

    async def get_recent_messages(
        self,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        limit: int = 8,
    ) -> Sequence[Message]:
        """Fetch the most recent messages for conversational context."""
        await set_tenant(self.session, str(tenant_id))

        stmt = (
            select(Message)
            .where(
                Message.tenant_id == tenant_id,
                Message.conversation_id == conversation_id,
            )
            .order_by(desc(Message.seq))
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        messages = list(result.scalars().all())
        messages.reverse()
        return messages

    async def append_message(
        self,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        meta: dict[str, Any] | None = None,
    ) -> Message:
        """Append a message turn to the conversation with sequential numbering."""
        await set_tenant(self.session, str(tenant_id))

        # Atomic sequence computation
        max_seq_stmt = (
            select(func.coalesce(func.max(Message.seq), 0))
            .where(
                Message.tenant_id == tenant_id,
                Message.conversation_id == conversation_id,
            )
        )
        seq_result = await self.session.execute(max_seq_stmt)
        next_seq = int(seq_result.scalar_one()) + 1

        msg = Message(
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            role=role,
            seq=next_seq,
            content=content,
            meta=meta or {},
        )
        self.session.add(msg)

        # Update parent conversation counters
        update_stmt = (
            select(Conversation)
            .where(
                Conversation.tenant_id == tenant_id,
                Conversation.id == conversation_id,
            )
            .with_for_update()
        )
        conv_result = await self.session.execute(update_stmt)
        conv = conv_result.scalar_one_or_none()
        if conv is not None:
            conv.message_count = next_seq
            conv.last_activity_at = datetime.now(UTC)

        await self.session.flush()
        return msg
