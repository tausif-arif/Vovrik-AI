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

import asyncio
import hashlib
import time
import uuid
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import Request, Response
from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import select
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
    TeaserRequest,
    TeaserResponse,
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
from app.models.tracing import ContentGap, ToolCall, UsageRecord
from app.services import conversations as legacy_conversations
from app.services import trace_recorder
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

    def build_teaser(self, tenant: Tenant, payload: TeaserRequest) -> TeaserResponse:
        """Return a page-aware proactive greeting teaser driven by tenant config."""
        settings = tenant.settings or {}
        greeting = (settings.get("greeting") or "").strip()
        biz_name = settings.get("business_name") or tenant.name
        page_label = (payload.section or payload.heading or payload.page_title or "").strip()
        if greeting:
            return TeaserResponse(text=greeting)
        if page_label:
            return TeaserResponse(
                text=f"Hi! Looking at {page_label[:60]}? Ask me anything about {biz_name}."
            )
        return TeaserResponse(text=f"Hi! Ask me anything about {biz_name}.")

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

        # Keep sanitized text as the user turn so untrusted browser context tags cannot inject facts
        if lc_messages:
            lc_messages[-1] = HumanMessage(content=user_display)

        # 5. Commit user message to database so visitor input survives any downstream outage
        await self.session.commit()
        await set_tenant(self.session, str(tenant.id))

        # 6. Build initial graph state (verify offering context IDs against Postgres)
        initial_tool_results = await self._extract_initial_tool_context(
            payload.offering_context or payload.product_context or payload.service_context,
            tenant.id,
        )
        conv_state = conversation.state or {}
        task_state = conv_state.get("task_state", {})

        initial_state = {
            "tenant_id": str(tenant.id),
            "session_id": str(widget_session.session_id),
            "conversation_id": str(conversation.id),
            "tenant_config": tenant_settings,
            "page_context": payload.page_context,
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
            "trace_meta": {},
            "steps_this_turn": 0,
            "zero_results_streak": 0,
        }

        graph_config = {
            "configurable": {
                "session": self.session,
                "tenant_id": str(tenant.id),
                "conversation_id": str(conversation.id),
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
            user_message=user_display,
            is_internal=False,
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
            lc_messages[-1] = HumanMessage(content=user_display)

        await self.session.commit()
        await set_tenant(self.session, str(tenant.id))

        # 4. Context & Graph state (verify offering context IDs against Postgres)
        offering_ctx = (
            payload.offering_context
            or payload.product_context
            or payload.card_context
        )
        initial_tool_results = await self._extract_initial_tool_context(offering_ctx, tenant.id)

        conv_state = conversation.state or {}
        task_state = conv_state.get("task_state", {})

        initial_state = {
            "tenant_id": str(tenant.id),
            "session_id": f"playground-{conversation_id}",
            "conversation_id": str(conversation.id),
            "tenant_config": tenant_settings,
            "page_context": payload.page_context,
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
            "trace_meta": {},
            "steps_this_turn": 0,
            "zero_results_streak": 0,
        }

        graph_config = {
            "configurable": {
                "session": self.session,
                "tenant_id": str(tenant.id),
                "conversation_id": str(conversation.id),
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
            user_message=user_display,
            is_internal=True,
        )

    async def _stream_graph_generator(
        self,
        initial_state: dict[str, Any],
        graph_config: dict[str, Any],
        conversation_id: uuid.UUID,
        tenant_id: uuid.UUID,
        user_message: str = "",
        is_internal: bool = False,
    ) -> AsyncIterator[str]:
        """Generator yielding SSE frames as LangGraph executes."""
        await set_tenant(self.session, str(tenant_id))
        started = time.perf_counter()

        yield StreamEvent(event="status", data={"text": "Thinking..."}).to_sse()

        node_labels = {
            "understand": "Understanding your question...",
            "retrieve": "Searching knowledge & catalog...",
            "evaluate": "Checking relevant details...",
            "respond": "Preparing response...",
        }
        final_state = dict(initial_state)
        try:
            async for event in graph.astream(initial_state, config=graph_config):
                for node_name, state_update in event.items():
                    if state_update:
                        final_state.update(state_update)
                    yield StreamEvent(
                        event="status",
                        data={
                            "node": node_name,
                            "text": node_labels.get(node_name, "Thinking..."),
                        },
                    ).to_sse()
        except Exception as exc:
            logger.error("graph_stream_failed", exc_info=True)
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            try:
                await trace_recorder.record_turn(
                    self.session,
                    tenant_id=tenant_id,
                    conversation_id=conversation_id,
                    session_id=str(initial_state.get("session_id") or ""),
                    user_message=user_message,
                    response_content=None,
                    provider="unknown",
                    model="",
                    status="failed",
                    latency_ms_total=elapsed_ms,
                    error_code=type(exc).__name__,
                    error_message=str(exc)[:500],
                )
                await self.session.commit()
            except Exception:
                await self.session.rollback()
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

        # Stream prose progressively via delta events before committing structured blocks
        prose_parts = [
            str(b.get("content") or "")
            for b in blocks
            if b.get("type") in ("text", "summary_confirm") and b.get("content")
        ]
        prose_stream_text = "\n\n".join(prose_parts).strip()
        first_token_ms = int((time.perf_counter() - started) * 1000)
        if prose_stream_text:
            tokens = prose_stream_text.split(" ")
            step = 3
            for i in range(0, len(tokens), step):
                chunk = " ".join(tokens[i : i + step])
                if i + step < len(tokens):
                    chunk += " "
                yield StreamEvent(event="delta", data={"text": chunk}).to_sse()
                await asyncio.sleep(0.01)

        yield StreamEvent(event="blocks", data={"blocks": blocks}).to_sse()

        text_content = self._blocks_to_text(blocks)

        total_ms = int((time.perf_counter() - started) * 1000)
        trace_meta = final_state.get("trace_meta") or {}
        understanding_obj = final_state.get("understanding")
        understanding_dict = (
            understanding_obj.model_dump(mode="json")
            if hasattr(understanding_obj, "model_dump")
            else None
        )
        in_tok = int(trace_meta.get("input_tokens", 0) or 0)
        out_tok = int(trace_meta.get("output_tokens", 0) or 0)
        cost_val = float(trace_meta.get("cost_usd", 0.0) or 0.0)
        provider_name = str(trace_meta.get("provider") or "unknown")
        model_name = str(trace_meta.get("model") or "")
        retrieval_hits = int(trace_meta.get("retrieval_hits", 0) or 0)
        zero_result = bool(trace_meta.get("zero_result", False))

        trace = await trace_recorder.record_turn(
            self.session,
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            session_id=str(initial_state.get("session_id") or ""),
            user_message=user_message,
            response_content=text_content or None,
            provider=provider_name,
            model=model_name,
            status="completed",
            latency_ms_total=total_ms,
            latency_ms_first_token=first_token_ms,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_usd=cost_val,
            steps=int(final_state.get("steps_this_turn", 0) or 0),
            retrieval_hits=retrieval_hits,
            zero_result=zero_result,
            understanding=understanding_dict,
        )

        # Persist tool calls and usage accounting in the same transaction
        for idx, tc in enumerate(trace_meta.get("tool_calls") or [], start=1):
            parsed_ids: list[uuid.UUID] = []
            for raw_id in tc.get("result_ids") or []:
                try:
                    parsed_ids.append(uuid.UUID(str(raw_id)))
                except (ValueError, TypeError):
                    continue
            self.session.add(
                ToolCall(
                    id=uuid.uuid4(),
                    tenant_id=tenant_id,
                    trace_id=trace.id,
                    step=idx,
                    tool_name=str(tc.get("tool") or "unknown")[:64],
                    arguments=tc.get("arguments") or {},
                    result_count=tc.get("result_count"),
                    result_ids=parsed_ids,
                    ok=bool(tc.get("ok", True)),
                    latency_ms=tc.get("latency_ms"),
                )
            )
            trace.tool_calls_count += 1

        if in_tok > 0 or out_tok > 0:
            self.session.add(
                UsageRecord(
                    id=uuid.uuid4(),
                    tenant_id=tenant_id,
                    trace_id=trace.id,
                    conversation_id=conversation_id,
                    provider=provider_name[:16],
                    model=model_name[:128] or "unknown",
                    purpose="compose",
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cost_usd=Decimal(str(round(cost_val, 6))),
                    latency_ms=total_ms,
                )
            )

        if zero_result and not is_internal and user_message.strip():
            intent_str = (
                understanding_obj.intent.primary_intent
                if understanding_obj is not None
                else None
            )
            await self._record_content_gap(
                tenant_id=tenant_id,
                conversation_id=conversation_id,
                trace_id=trace.id,
                query=user_message,
                intent=intent_str,
            )

        # Persist assistant's reply and updated task state in database
        conv = await self.repo.get_conversation(tenant_id, conversation_id)
        assistant_msg = await self.repo.append_message(
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            role="assistant",
            content=text_content or "(rich response)",
            trace_id=trace.id,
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
                trace_id=str(trace.id),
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
        import re

        cleaned = re.split(
            r"\n\n\[(?:Inquired|Selected|Offering|Context)\b",
            raw_message,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0].strip()
        return cleaned or raw_message

    async def _extract_initial_tool_context(
        self, offering_ctx: dict[str, Any] | None, tenant_id: uuid.UUID
    ) -> list[dict[str, Any]]:
        """Resolve an untrusted browser offering context strictly by verified DB lookup."""
        if not offering_ctx or not isinstance(offering_ctx, dict):
            return []
        from app.agent.tools import _format_catalog_row
        from app.models.catalog import CatalogItem

        raw_id = offering_ctx.get("id") or offering_ctx.get("item_id")
        if raw_id:
            try:
                item_uuid = uuid.UUID(str(raw_id))
                db_items = await self.repo.get_catalog_items_for_hydration(tenant_id, [item_uuid])
                row = db_items.get(str(item_uuid))
                if row is not None:
                    return [{"tool": "search_catalog", "result": [_format_catalog_row(row)]}]
            except (ValueError, TypeError):
                pass

        raw_name = str(offering_ctx.get("name") or "").strip()
        if raw_name:
            stmt = (
                select(CatalogItem)
                .where(
                    CatalogItem.tenant_id == tenant_id,
                    CatalogItem.status == "active",
                    CatalogItem.is_published.is_(True),
                    CatalogItem.name == raw_name,
                )
                .limit(1)
            )
            row = (await self.session.execute(stmt)).scalar_one_or_none()
            if row is not None:
                return [{"tool": "search_catalog", "result": [_format_catalog_row(row)]}]
        return []

    async def _record_content_gap(
        self,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        trace_id: uuid.UUID,
        query: str,
        intent: str | None = None,
    ) -> None:
        """Record or increment an unanswered customer question for the Train -> Gaps inbox."""
        normalised = " ".join(query.lower().split())
        if not normalised:
            return
        query_hash = hashlib.sha256(normalised.encode()).hexdigest()

        existing = await self.session.execute(
            select(ContentGap).where(
                ContentGap.tenant_id == tenant_id,
                ContentGap.query_hash == query_hash,
            )
        )
        found = existing.scalar_one_or_none()
        now = datetime.now(UTC)
        if found is not None:
            found.occurrences += 1
            found.last_seen_at = now
            found.trace_id = trace_id
        else:
            self.session.add(
                ContentGap(
                    id=uuid.uuid4(),
                    tenant_id=tenant_id,
                    trace_id=trace_id,
                    conversation_id=conversation_id,
                    normalized_query=normalised[:2000],
                    query_hash=query_hash,
                    intent=intent,
                    asked_question=True,
                    occurrences=1,
                    last_seen_at=now,
                )
            )
        await self.session.flush()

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
                            "location": row.location or {},
                            "contact": row.contact or {},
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
