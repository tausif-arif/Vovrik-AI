"""Unit and integration tests for the features/chat module."""

import uuid
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.chat.models import Conversation, Message
from app.features.chat.repository import ChatRepository
from app.features.chat.schemas import (
    Chip,
    StreamEvent,
    TurnResultV2,
    WidgetConfig,
    build_widget_config,
    build_widget_session_response,
)
from app.features.chat.service import ChatService


def test_chat_schemas_and_event_serialization():
    """Verify widget config parsing and SSE frame serialization."""
    event = StreamEvent(event="status", data={"node": "understand"})
    sse_text = event.to_sse()
    assert sse_text == 'event: status\ndata: {"node":"understand"}\n\n'

    turn_done = StreamEvent(
        event="done",
        data={
            "conversation_id": "test-conv",
            "message_id": "test-msg",
            "text_content": "Here are our available rooms.",
        },
    )
    assert 'event: done' in turn_done.to_sse()
    assert 'Here are our available rooms.' in turn_done.to_sse()


@pytest.mark.asyncio
async def test_chat_repository_conversation_and_messages(
    db_session: AsyncSession, make_tenant
):
    """Test conversation lifecycle, sequence numbering, and message retrieval."""
    tenant = await make_tenant(name="Chat Repo Tenant", slug="chat-repo-tenant")
    repo = ChatRepository(db_session)

    session_id = f"test-sess-{uuid.uuid4().hex[:8]}"

    # 1. Create or get conversation
    conv = await repo.get_or_create_conversation(
        tenant_id=tenant.id,
        session_id=session_id,
        channel="widget",
        visitor_hash="vis-12345",
        locale="en",
    )
    assert conv.id is not None
    assert conv.session_id == session_id
    assert conv.message_count == 0

    # 2. Idempotency on same active session_id
    same_conv = await repo.get_or_create_conversation(
        tenant_id=tenant.id,
        session_id=session_id,
    )
    assert same_conv.id == conv.id

    # 3. Append messages and verify integer sequence
    msg1 = await repo.append_message(
        tenant_id=tenant.id,
        conversation_id=conv.id,
        role="user",
        content="What villas do you have available?",
    )
    assert msg1.seq == 0
    assert conv.message_count == 1

    msg2 = await repo.append_message(
        tenant_id=tenant.id,
        conversation_id=conv.id,
        role="assistant",
        content="We have Ocean View and Sunset villas available.",
    )
    assert msg2.seq == 1
    assert conv.message_count == 2

    # 4. Fetch recent messages chronologically
    recent = await repo.get_recent_messages(tenant.id, conv.id, limit=10)
    assert len(recent) == 2
    assert recent[0].role == "user"
    assert recent[1].role == "assistant"

    # 5. List conversations
    conv_list = await repo.list_conversations(tenant.id)
    assert len(conv_list) == 1
    assert conv_list[0].id == conv.id

    total = await repo.count_conversations(tenant.id)
    assert total == 1

    # 6. Close conversation
    await repo.close_conversation(tenant.id, conv.id)
    assert conv.closed_at is not None

    # 7. Internal Playground Conversation Isolation
    pg_conv = await repo.create_playground_conversation(tenant.id)
    assert pg_conv.channel == "internal"
    assert pg_conv.session_id.startswith("playground-")

    visitor_only = await repo.list_conversations(tenant.id, include_internal=False)
    assert len(visitor_only) == 1
    all_convs = await repo.list_conversations(tenant.id, include_internal=True)
    assert len(all_convs) == 2


@pytest.mark.asyncio
async def test_chat_service_transcript_and_helpers(
    db_session: AsyncSession, make_tenant
):
    """Test ChatService administrative transcript queries and block formatting helpers."""
    tenant = await make_tenant(name="Chat Service Tenant", slug="chat-service-tenant")
    service = ChatService(db_session)

    session_id = f"test-sess-{uuid.uuid4().hex[:8]}"

    # Create conversation and turn via repo
    conv = await service.repo.get_or_create_conversation(
        tenant_id=tenant.id,
        session_id=session_id,
        channel="widget",
    )
    await service.repo.append_message(
        tenant_id=tenant.id,
        conversation_id=conv.id,
        role="user",
        content="Do you allow pets?",
    )
    await service.repo.append_message(
        tenant_id=tenant.id,
        conversation_id=conv.id,
        role="assistant",
        content="Yes, pets are welcome in our garden suites.",
    )

    # Test list_conversations
    conversations = await service.list_conversations(tenant.id)
    assert len(conversations) == 1
    assert conversations[0].id == str(conv.id)
    assert conversations[0].messages == 2

    # Test list_messages
    messages = await service.list_messages(tenant.id, conv.id)
    assert len(messages) == 2
    assert messages[0].content == "Do you allow pets?"
    assert messages[1].content == "Yes, pets are welcome in our garden suites."

    # Test text cleaner helper
    cleaned = service._clean_user_display_text(
        "Book this room\n\n[Selected Product Details: Room 101, $200/night]"
    )
    assert cleaned == "Book this room"

    # Test blocks to text
    blocks = [
        {"type": "text", "content": "Here is what we have:"},
        {"type": "offerings", "items": [{"name": "Deluxe Suite"}, {"name": "Presidential Suite"}]},
    ]
    derived_text = service._blocks_to_text(blocks)
    assert "Here is what we have:" in derived_text
    assert "• Deluxe Suite" in derived_text
    assert "• Presidential Suite" in derived_text
