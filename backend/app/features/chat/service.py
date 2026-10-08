"""Business logic and orchestration service for chat sessions and conversational turns.

Coordinates:
------------
1. Widget Session Initialization:
   - Exchanging public widget keys for scoped session JWTs.
   - Initializing visitor telemetry and browser cookies.
2. Configuration Delivery:
   - Extracting branding, greetings, quick-reply chips, and contact fallbacks.
3. LangGraph Streaming Conversation Turns:
   - Rate limiting and budget guardrail checks.
   - Message persistence in chronological order.
   - Calling the agent graph and yielding SSE event frames.
   - Hydrating catalog item cards dynamically from the database.
4. Admin Conversation Transcripts:
   - Fetching and inspecting visitor conversations and turns.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from typing import Any

from fastapi import Request, Response
from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.graph import graph
from app.agent.state import MemorySummary
from app.config import Settings
from app.db.rls import set_tenant
from app.errors import NotFound, RateLimited, ValidationFailed
from app.features.chat.models import Conversation, Message
from app.features.chat.repository import ChatRepository
from app.features.chat.schemas import (
    ChatRequest,
    ConversationResponse,
    MessageResponse,
    PlaygroundRequest,
    StreamEvent,
    TurnContactAction,
    TurnResultV2,
    WidgetConfigResponse,
    WidgetSessionResponse,
    build_widget_config,
    build_widget_session_response,
)
from app.integrations.metrics import RATE_LIMITED as RATE_LIMITED_METRIC
from app.llm.router import LLMRouter
from app.logging import get_logger
from app.models.tenant import Tenant
from app.services import conversations as legacy_conversations
from app.services.tenants import ResolvedWidgetTenant
from app.services.widget_sessions import (
    WidgetSession,
    create_widget_token,
    hash_visitor,
    new_session_id,
)

logger = get_logger("app.features.chat.service")

# Fallback contact actions if none are configured in tenant settings
DEFAULT_CONTACT_ACTIONS: list[dict[str, str]] = [
    {"id": "call_us", "label": "Call us", "kind": "phone", "value": ""},
]


class ChatService:
    """Manages chat workflows for public widget visitors and back-office administrators."""

    def __init__(self, session: AsyncSession, repo: ChatRepository | None = None) -> None:
        self.session = session
        self.repo = repo or ChatRepository(session)

    # -------------------------------------------------------------------------
    # Widget Gateway & Session Management
    # -------------------------------------------------------------------------

    async def create_widget_session(
        self,
        request: Request,
        response: Response,
        tenant: Tenant,
        settings: Settings,
    ) -> WidgetSessionResponse:
        """Create a stateless signed session token for a visitor booting the widget."""
        session_id = new_session_id()
        client_ip = request.client.host if request.client else None
        user_agent = request.headers.get("user-agent")
        visitor_id = hash_visitor(client_ip, user_agent, settings.visitor_hash_salt)

        token, _expires_at = create_widget_token(
            settings=settings,
            tenant_id=tenant.id,
            session_id=session_id,
            visitor_id=visitor_id,
        )

        # Set HTTP-only cookie so browser reloads can resume the active session
        response.set_cookie(
            key=f"sa_sid_{tenant.id}",
            value=str(session_id),
            max_age=settings.session_token_ttl_seconds,
            httponly=True,
            samesite="none",
            secure=True,
        )

        return build_widget_session_response(
            session_token=token,
            expires_in=settings.session_token_ttl_seconds,
            tenant=tenant,
        )

    def get_widget_config(self, tenant: Tenant) -> WidgetConfigResponse:
        """Return the presentation configuration for the customer's chat widget."""
        return WidgetConfigResponse(widget=build_widget_config(tenant))

    # -------------------------------------------------------------------------
    # Conversational Turn Execution & SSE Streaming
    # -------------------------------------------------------------------------

    async def stream_turn(
        self,
        request: Request,
        payload: ChatRequest,
        resolved: ResolvedWidgetTenant,
        widget_session: WidgetSession,
        settings: Settings,
        llm: LLMRouter,
    ) -> AsyncIterator[str]:
        """Execute a conversational turn through LangGraph and yield Server-Sent Events (SSE)."""
        tenant = resolved.tenant
        tenant_settings: dict[str, Any] = tenant.settings or {}

        # 1. Input validation & rate limits
        self._validate_message_length(payload.message, tenant_settings)
        await self._check_session_rate_limit(request, widget_session, resolved, settings)
        await legacy_conversations.require_budget(self.session, tenant.id, settings)

        # 2. Clean display message by stripping structured context tags if present
        user_display = self._clean_user_display_text(payload.message)

        # 3. Fetch or initialize active conversation and record user's turn
        conversation = await self.repo.get_or_create_conversation(
            tenant_id=tenant.id,
            session_id=str(widget_session.session_id),
            visitor_hash=widget_session.visitor_id,
            locale=tenant.default_locale,
            vertical_pack_slug=tenant.vertical_pack_slug,
        )
        await self.repo.append_message(
            tenant_id=tenant.id,
            conversation_id=conversation.id,
            role="user",
            content=user_display,
        )

        # 4. Prepare message history for the AI state machine
        db_messages = await self.repo.get_recent_messages(
            tenant_id=tenant.id,
            conversation_id=conversation.id,
            limit=20,
        )
        lc_messages = []
        for msg in db_messages:
            if msg.role == "user":
                lc_messages.append(HumanMessage(content=msg.content))
            elif msg.role == "assistant":
                lc_messages.append(AIMessage(content=msg.content))

        # Give the AI graph the raw message including full product/service context
        if lc_messages:
            lc_messages[-1] = HumanMessage(content=payload.message)

        # 5. Commit user message to database so visitor input survives any downstream outage
        await self.session.commit()
        await set_tenant(self.session, str(tenant.id))

        # 6. Build initial graph state
        initial_tool_results = self._extract_initial_tool_context(payload)
        conv_state = conversation.state or {}
        task_state = conv_state.get("task_state", {})

        initial_state = {
            "tenant_id": str(tenant.id),
            "session_id": str(widget_session.session_id),
            "tenant_config": tenant_settings,
            "messages": lc_messages,
            "memory": MemorySummary(),
            "understanding": None,
            "tool_results": initial_tool_results,
            "active_task": task_state.get("active_task"),
            "slot_state": task_state.get("slot_state", {}),
            "last_question": task_state.get("last_question"),
            "last_slot_asked": task_state.get("last_slot_asked"),
            "blocks": [],
            "skip_generate": False,
            "final_response": None,
            "contact_actions": [],
            "steps_this_turn": 0,
            "zero_results_streak": 0,
        }

        graph_config = {
            "configurable": {
                "session": self.session,
                "tenant_id": str(tenant.id),
                "tenant_config": tenant_settings,
                "embeddings": getattr(request.app.state, "embeddings", None),
                "vectors": getattr(request.app.state, "vectors", None),
                "llm": llm,
            },
            "recursion_limit": 5,
        }

        # 7. Execute graph and stream events
        return self._stream_graph_generator(
            initial_state=initial_state,
            graph_config=graph_config,
            conversation_id=conversation.id,
            tenant_id=tenant.id,
        )

    async def stream_playground_turn(
        self,
        request: Request,
        payload: PlaygroundRequest,
        tenant_id: uuid.UUID,
        llm: LLMRouter,
    ) -> AsyncIterator[str]:
        """Execute one test turn as operator inside the admin playground simulator."""
        tenant = await self.session.get(Tenant, tenant_id)
        if tenant is None:
            raise NotFound("tenant", str(tenant_id))

        tenant_settings: dict[str, Any] = tenant.settings or {}

        # 1. Lookup existing conversation or initialize an internal test conversation
        conversation_id: uuid.UUID
        if payload.conversation_id:
            try:
                conversation_id = uuid.UUID(payload.conversation_id)
            except (ValueError, TypeError):
                raise ValidationFailed("invalid conversation_id format")
            conversation = await self.repo.get_conversation(tenant_id, conversation_id)
            if conversation is None:
                raise NotFound("conversation", str(payload.conversation_id))
        else:
            conversation = await self.repo.create_playground_conversation(
                tenant_id=tenant.id,
                locale=tenant.default_locale,
                vertical_pack_slug=tenant.vertical_pack_slug,
            )
            conversation_id = conversation.id
            await self.session.commit()
            await set_tenant(self.session, str(tenant.id))

        # 2. Append operator test message
        user_display = self._clean_user_display_text(payload.message)
        await self.repo.append_message(
            tenant_id=tenant.id,
            conversation_id=conversation_id,
            role="user",
            content=user_display,
        )

        # 3. Assemble chat history
        db_messages = await self.repo.get_recent_messages(
            tenant_id=tenant.id,
            conversation_id=conversation_id,
            limit=20,
        )
        lc_messages = []
        for msg in db_messages:
            if msg.role == "user":
                lc_messages.append(HumanMessage(content=msg.content))
            elif msg.role == "assistant":
                lc_messages.append(AIMessage(content=msg.content))

        if lc_messages:
            lc_messages[-1] = HumanMessage(content=payload.message)

        await self.session.commit()
        await set_tenant(self.session, str(tenant.id))

        # 4. Context & Graph state
        initial_tool_results = []
        offering_ctx = (
            payload.offering_context
            or payload.product_context
            or payload.card_context
        )
        if offering_ctx and isinstance(offering_ctx, dict):
            initial_tool_results.append({
                "tool": "search_catalog",
                "result": [offering_ctx],
            })

        conv_state = conversation.state or {}
        task_state = conv_state.get("task_state", {})

        initial_state = {
            "tenant_id": str(tenant.id),
            "session_id": f"playground-{conversation_id}",
            "tenant_config": tenant_settings,
            "messages": lc_messages,
            "memory": MemorySummary(),
            "understanding": None,
            "tool_results": initial_tool_results,
            "active_task": task_state.get("active_task"),
            "slot_state": task_state.get("slot_state", {}),
            "last_question": task_state.get("last_question"),
            "last_slot_asked": task_state.get("last_slot_asked"),
            "blocks": [],
            "skip_generate": False,
            "final_response": None,
            "contact_actions": [],
            "steps_this_turn": 0,
            "zero_results_streak": 0,
        }

        graph_config = {
            "configurable": {
                "session": self.session,
                "tenant_id": str(tenant.id),
                "tenant_config": tenant_settings,
                "embeddings": getattr(request.app.state, "embeddings", None),
                "vectors": getattr(request.app.state, "vectors", None),
                "llm": llm,
            },
            "recursion_limit": 5,
        }

        return self._stream_graph_generator(
            initial_state=initial_state,
            graph_config=graph_config,
            conversation_id=conversation_id,
            tenant_id=tenant.id,
        )

    async def _stream_graph_generator(
        self,
        initial_state: dict[str, Any],
        graph_config: dict[str, Any],
        conversation_id: uuid.UUID,
        tenant_id: uuid.UUID,
    ) -> AsyncIterator[str]:
        """Generator yielding SSE frames as LangGraph executes."""
        await set_tenant(self.session, str(tenant_id))

        yield StreamEvent(event="status", data={"text": "Thinking..."}).to_sse()

        final_state = dict(initial_state)
        try:
            async for event in graph.astream(initial_state, config=graph_config):
                for node_name, state_update in event.items():
                    if state_update:
                        final_state.update(state_update)
                    yield StreamEvent(event="status", data={"node": node_name}).to_sse()
        except Exception:
            logger.error("graph_stream_failed", exc_info=True)
            yield StreamEvent(
                event="error",
                data={"message": "Something went wrong. Please try again."},
            ).to_sse()
            return

        # Extract or construct response blocks
        blocks = final_state.get("blocks", [])
        if not blocks:
            prose = final_state.get("final_response")
            if prose:
                blocks = [{"type": "text", "content": prose}]
            else:
                blocks = [{
                    "type": "text",
                    "content": "I would be happy to help with that. Could you share a few more details about what you need?",
                }]

        # Hydrate item blocks (products/services/offerings) with fresh database rows
        blocks = await self._hydrate_blocks(blocks, tenant_id)

        yield StreamEvent(event="blocks", data={"blocks": blocks}).to_sse()

        text_content = self._blocks_to_text(blocks)
        if text_content:
            yield StreamEvent(event="delta", data={"text": text_content}).to_sse()

        # Persist assistant's reply and updated task state in database
        conv = await self.repo.get_conversation(tenant_id, conversation_id)
        assistant_msg = await self.repo.append_message(
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            role="assistant",
            content=text_content or "(rich response)",
        )

        new_task_state = {
            "active_task": final_state.get("active_task"),
            "slot_state": final_state.get("slot_state", {}),
            "last_question": final_state.get("last_question"),
            "last_slot_asked": final_state.get("last_slot_asked"),
        }
        if conv is not None:
            conv.state = {**(conv.state or {}), "task_state": new_task_state}

        await self.session.commit()

        # Build contact action fallbacks
        raw_contact_actions = final_state.get("contact_actions")
        if not raw_contact_actions:
            tenant_cfg = final_state.get("tenant_config") or {}
            raw_contact_actions = self._extract_contact_actions(tenant_cfg)
        norm_contact_actions = [self._normalise_action(a) for a in raw_contact_actions]

        # Emit completion frame
        yield StreamEvent(
            event="done",
            data=TurnResultV2(
                conversation_id=str(conversation_id),
                message_id=str(assistant_msg.id),
                text_content=text_content,
                blocks=blocks,
                contact_actions=norm_contact_actions,
                finish_reason="stop",
            ).model_dump(mode="json"),
        ).to_sse()

    # -------------------------------------------------------------------------
    # Admin Conversation Management
    # -------------------------------------------------------------------------

    async def list_conversations(
        self,
        tenant_id: uuid.UUID,
        include_internal: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> Sequence[ConversationResponse]:
        """List recent visitor conversations for the admin dashboard."""
        conversations = await self.repo.list_conversations(
            tenant_id, include_internal=include_internal, limit=limit, offset=offset
        )
        return [
            ConversationResponse(
                id=str(conv.id),
                visitor=conv.visitor_hash[:8] if conv.visitor_hash else None,
                session_id=conv.session_id,
                channel=conv.channel,
                visitor_hash=conv.visitor_hash,
                locale=conv.locale,
                state=conv.state or {},
                feedback_state=conv.feedback_state,
                messages=conv.message_count,
                message_count=conv.message_count,
                last_activity_at=conv.last_activity_at or conv.created_at,
                created_at=conv.created_at,
            )
            for conv in conversations
        ]

    async def list_messages(
        self,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
    ) -> Sequence[MessageResponse]:
        """Fetch all messages for a specific conversation in chronological order."""
        messages = await self.repo.list_conversation_messages(tenant_id, conversation_id)
        return [
            MessageResponse(
                id=str(msg.id),
                conversation_id=str(msg.conversation_id),
                role=msg.role,
                content=msg.content,
                seq=msg.seq,
                created_at=msg.created_at,
            )
            for msg in messages
        ]

    async def close_conversation(
        self,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
    ) -> None:
        """Mark a conversation as closed."""
        await self.repo.close_conversation(tenant_id, conversation_id)
        await self.session.commit()

    # -------------------------------------------------------------------------
    # Internal Helpers
    # -------------------------------------------------------------------------

    def _validate_message_length(self, message: str, tenant_settings: dict[str, Any]) -> None:
        """Enforce configured message length ceiling."""
        limit = int(tenant_settings.get("max_message_chars", 1000))
        if len(message) > limit:
            raise ValidationFailed(f"message is longer than {limit} characters")

    async def _check_session_rate_limit(
        self,
        request: Request,
        widget_session: WidgetSession,
        resolved: ResolvedWidgetTenant,
        settings: Settings,
    ) -> None:
        """Ensure visitor has not exceeded rate limits for this session."""
        limiter = request.app.state.rate_limiter
        fingerprint = hash_visitor(None, str(widget_session.session_id), settings.visitor_hash_salt)
        allowed, _count, retry_after = await limiter.check(
            f"rl:session:{fingerprint}",
            resolved.tenant.rate_limit_per_session_per_min,
        )
        if not allowed:
            RATE_LIMITED_METRIC.labels(scope="session").inc()
            raise RateLimited(
                f"too many messages; retry in {retry_after}s",
                headers={"Retry-After": str(retry_after)},
            )

    def _clean_user_display_text(self, raw_message: str) -> str:
        """Strip internal context markers injected by widget for display storage."""
        cleaned = raw_message
        for marker in [
            "\n\n[Selected Product Details:",
            "\n\n[Inquired Product:",
            "\n\n[Inquired Service:",
            "\n\n[Selected Offering:",
            "\n\n[Offering Details:",
            "\n\n[Context:",
        ]:
            if marker in cleaned:
                cleaned = cleaned.split(marker)[0].strip()
        return cleaned or raw_message

    def _extract_initial_tool_context(self, payload: ChatRequest) -> list[dict[str, Any]]:
        """Extract explicit offering/product contexts into initial tool results."""
        offering_ctx = (
            payload.offering_context
            or payload.product_context
            or payload.service_context
        )
        if offering_ctx and isinstance(offering_ctx, dict):
            return [{"tool": "search_catalog", "result": [offering_ctx]}]
        return []

    async def _hydrate_blocks(
        self, blocks: list[dict[str, Any]], tenant_id: uuid.UUID
    ) -> list[dict[str, Any]]:
        """Populate catalog item blocks with full details (name, price, images) from DB."""
        all_ids: set[str] = set()
        for block in blocks:
            btype = block.get("type")
            if btype in ("offerings", "products", "services", "cards"):
                all_ids.update(block.get("item_ids", []))
            elif btype == "itinerary":
                for day in block.get("days", []):
                    for item in day.get("items", []):
                        if item.get("id"):
                            all_ids.add(item["id"])

        if not all_ids:
            return blocks

        valid_uuids: list[uuid.UUID] = []
        for iid in all_ids:
            try:
                valid_uuids.append(uuid.UUID(iid))
            except (ValueError, TypeError):
                continue

        if not valid_uuids:
            return blocks

        db_items = await self.repo.get_catalog_items_for_hydration(tenant_id, valid_uuids)

        hydrated: list[dict[str, Any]] = []
        for block in blocks:
            btype = block.get("type")
            if btype in ("offerings", "products", "services", "cards"):
                items = []
                for iid in block.get("item_ids", []):
                    row = db_items.get(iid)
                    if row is not None:
                        img = None
                        if row.media and isinstance(row.media, list) and len(row.media) > 0:
                            first = row.media[0]
                            if isinstance(first, dict):
                                img = first.get("url")
                            elif isinstance(first, str):
                                img = first
                        if not img and isinstance(row.attributes, dict):
                            img = row.attributes.get("image_url") or row.attributes.get("image")

                        items.append({
                            "id": str(row.id),
                            "entity_type": row.entity_type,
                            "name": row.name,
                            "description": row.description,
                            "image": img,
                            "image_url": img,
                            "price_state": row.price_state,
                            "price_min": float(row.price_min) if row.price_min else None,
                            "currency": row.currency,
                            "availability_state": row.availability_state,
                            "attributes": row.attributes or {},
                        })
                hydrated.append({**block, "items": items})
            elif btype == "itinerary":
                hydrated_days = []
                for day in block.get("days", []):
                    hydrated_items = []
                    for slot in day.get("items", []):
                        row = db_items.get(slot.get("id", ""))
                        if row is not None:
                            hydrated_items.append({
                                **slot,
                                "name": row.name,
                                "entity_type": row.entity_type,
                            })
                        else:
                            hydrated_items.append(slot)
                    hydrated_days.append({**day, "items": hydrated_items})
                hydrated.append({**block, "days": hydrated_days})
            else:
                hydrated.append(block)

        return hydrated

    def _blocks_to_text(self, blocks: list[dict[str, Any]]) -> str:
        """Derive plain text representation from structured response blocks."""
        parts: list[str] = []
        for block in blocks:
            btype = block.get("type")
            if btype == "text" or btype == "summary_confirm":
                parts.append(block.get("content", ""))
            elif btype in ("offerings", "products", "services", "cards"):
                for item in block.get("items", []):
                    parts.append(f"• {item.get('name', '')}")
            elif btype == "itinerary":
                for day in block.get("days", []):
                    parts.append(f"Day {day.get('day')}: {day.get('title', '')}")
                    for slot in day.get("items", []):
                        parts.append(f"  - {slot.get('name', '')} ({slot.get('time', '')})")
            elif btype == "chips":
                labels = [o.get("label", "") for o in block.get("options", [])]
                parts.append("Options: " + ", ".join(labels))
        return "\n".join(p for p in parts if p).strip()

    def _normalise_action(self, action: dict[str, Any]) -> TurnContactAction:
        """Convert a raw dictionary action into a validated schema object."""
        return TurnContactAction(
            id=str(action.get("id") or action.get("kind") or "contact"),
            label=str(action.get("label") or "Contact us"),
            kind=action.get("kind", "link"),
            value=str(action.get("value") or ""),
        )

    def _extract_contact_actions(self, tenant_settings: dict[str, Any]) -> list[dict[str, str]]:
        """Fetch configured contact actions from tenant settings or provide defaults."""
        configured = tenant_settings.get("actions")
        if not isinstance(configured, list) or not configured:
            return [dict(action) for action in DEFAULT_CONTACT_ACTIONS]
        actions: list[dict[str, str]] = []
        for action in configured:
            if not isinstance(action, dict):
                continue
            actions.append({
                "id": str(action.get("id") or action.get("kind") or "contact"),
                "label": str(action.get("label") or "Contact us"),
                "kind": str(action.get("kind") or "link"),
                "value": str(action.get("value") or ""),
            })
        return actions or [dict(action) for action in DEFAULT_CONTACT_ACTIONS]
