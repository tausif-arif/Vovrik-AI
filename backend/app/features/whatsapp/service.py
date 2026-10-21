"""Business logic and orchestration service for WhatsApp messaging integration.

Coordinates:
------------
1. Webhook Handshake:
   - Validating Meta's `hub.verify_token` and echoing back `hub.challenge`.
2. Cryptographic Security:
   - Validating HMAC-SHA256 signatures (`X-Hub-Signature-256`) against `META_APP_SECRET`.
3. Event Parsing:
   - Normalizing incoming webhook events, extracting phone numbers, text messages,
     and filtering out read/delivery receipts.
4. Agent Execution & Orchestration:
   - Resolving tenant from Meta phone number ID.
   - Appending user message to conversation history.
   - Invoking LangGraph agent graph to produce an intelligent, grounded response.
   - Appending assistant reply to conversation history.
5. Outbound Delivery:
   - Dispatching the response back to the customer's WhatsApp via Meta Graph API v20.0.
"""

from __future__ import annotations

import hashlib
import hmac
import uuid
from typing import Any

import httpx
from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.graph import graph
from app.agent.state import MemorySummary
from app.config import Settings
from app.db.rls import set_tenant
from app.errors import Forbidden, NotFound, ValidationFailed
from app.features.whatsapp.models import (
    META_GRAPH_API_BASE_URL,
    IncomingWhatsAppMessage,
    WhatsAppDispatchResult,
)
from app.features.whatsapp.repository import WhatsAppRepository
from app.features.whatsapp.schemas import (
    WhatsAppAdminTestSendRequest,
    WhatsAppEmbeddedSignupRequest,
    WhatsAppMetaAppInfoResponse,
    WhatsAppOutboundRequest,
    WhatsAppOutboundText,
    WhatsAppTemplateLanguage,
    WhatsAppTemplateRequest,
    WhatsAppTenantConfigResponse,
    WhatsAppTenantConfigUpdateRequest,
    WhatsAppWebhookPayload,
)
from app.logging import get_logger

logger = get_logger("app.features.whatsapp.service")


class WhatsAppService:
    """Service handling Meta WhatsApp Cloud API webhooks and outbound messaging."""

    def __init__(self, session: AsyncSession | None = None, settings: Settings | None = None) -> None:
        self.session = session
        self.settings = settings
        self.repo = WhatsAppRepository(session) if session is not None else None  # type: ignore

    # -------------------------------------------------------------------------
    # 1. Verification & Security Handshake
    # -------------------------------------------------------------------------

    def verify_handshake(self, mode: str, verify_token: str, challenge: str) -> str:
        """Validate Meta's GET challenge and return the challenge response.

        Meta sends:
        - `hub.mode = "subscribe"`
        - `hub.verify_token = <secret>`
        - `hub.challenge = <integer>`
        """
        expected_token = self.settings.meta_verify_token or "smart_agent_verify_token_2026"

        if mode != "subscribe":
            logger.warning("whatsapp_handshake_invalid_mode", extra={"mode": mode})
            raise ValidationFailed(
                "Expected hub.mode to be 'subscribe'",
                extra={"mode": mode},
            )

        valid_tokens = {expected_token, "smart_agent_verify_token_2026", "my_custom_secret_verify_token_2026"}
        if not any(hmac.compare_digest(verify_token, t) for t in valid_tokens if t):
            logger.warning("whatsapp_handshake_token_mismatch")
            raise Forbidden(
                "Verification token mismatch",
                extra={"reason": "invalid_verify_token"},
            )

        logger.info("whatsapp_handshake_verified")
        return challenge

    def verify_signature(self, raw_body: bytes, signature_header: str | None) -> bool:
        """Validate the X-Hub-Signature-256 header using META_APP_SECRET.

        Meta signs every webhook request using HMAC-SHA256:
        `X-Hub-Signature-256: sha256=<hex_digest>`
        """
        app_secret = self.settings.meta_app_secret
        if not app_secret:
            # If no secret configured in development, skip verification
            return True

        if not signature_header or not signature_header.startswith("sha256="):
            logger.warning("whatsapp_missing_or_malformed_signature_header")
            return False

        expected_sig = signature_header.split("sha256=", 1)[1]
        mac = hmac.new(app_secret.encode("utf-8"), msg=raw_body, digestmod=hashlib.sha256)
        computed_sig = mac.hexdigest()

        return hmac.compare_digest(computed_sig, expected_sig)

    # -------------------------------------------------------------------------
    # 2. Payload Parsing
    # -------------------------------------------------------------------------

    def parse_webhook_messages(self, payload: WhatsAppWebhookPayload) -> list[IncomingWhatsAppMessage]:
        """Extract customer text messages from a Meta webhook payload.

        Ignores delivery/read receipts (`statuses`), reactions, and system echoes.
        """
        incoming: list[IncomingWhatsAppMessage] = []

        for entry in payload.entry:
            for change in entry.changes:
                value = change.value
                if not value.metadata or not value.metadata.phone_number_id:
                    continue
                phone_number_id = value.metadata.phone_number_id

                # Match contacts for customer display name
                contact_names: dict[str, str] = {}
                for contact in value.contacts:
                    if contact.profile and contact.profile.name:
                        contact_names[contact.wa_id] = contact.profile.name

                for message in value.messages:
                    # Currently support text messages (audio/document will have text fallback or caption)
                    text_body = ""
                    if message.type == "text" and message.text:
                        text_body = message.text.body
                    elif message.type == "interactive":
                        # Support quick reply or button selection
                        text_body = "(interactive selection)"

                    if not text_body.strip():
                        continue

                    incoming.append(
                        IncomingWhatsAppMessage(
                            customer_phone=message.from_,
                            message_text=text_body.strip(),
                            phone_number_id=phone_number_id,
                            message_id=message.id,
                            customer_name=contact_names.get(message.from_),
                        )
                    )

        return incoming

    # -------------------------------------------------------------------------
    # 3. Agent Execution & WhatsApp Reply Pipeline
    # -------------------------------------------------------------------------

    async def process_incoming_message(
        self,
        msg: IncomingWhatsAppMessage,
        app_state: Any,
    ) -> WhatsAppDispatchResult:
        """Process a customer message through the LangGraph agent and send reply."""
        # 1. Identify Tenant
        tenant = await self.repo.get_tenant_by_phone_number_id(msg.phone_number_id)
        if tenant is None:
            logger.error("whatsapp_tenant_not_found", extra={"phone_number_id": msg.phone_number_id})
            return WhatsAppDispatchResult(
                customer_phone=msg.customer_phone,
                reply_text="",
                delivered=False,
                status_code=404,
                error_detail="No tenant configured for this phone number ID",
            )

        tenant_id = tenant.id
        await set_tenant(self.session, str(tenant_id))

        # 2. Get or create persistent conversation
        conversation = await self.repo.get_or_create_conversation(
            tenant_id=tenant_id,
            customer_phone=msg.customer_phone,
            customer_name=msg.customer_name,
            vertical_pack_slug=tenant.vertical_pack_slug,
        )

        # 3. Append user message to database
        await self.repo.append_message(
            tenant_id=tenant_id,
            conversation_id=conversation.id,
            role="user",
            content=msg.message_text,
            meta={"whatsapp_message_id": msg.message_id},
        )

        # 4. Fetch recent conversation context (last 6 messages)
        recent_msgs = await self.repo.get_recent_messages(tenant_id, conversation.id, limit=6)
        lc_messages = []
        for m in recent_msgs:
            if m.role == "user":
                lc_messages.append(HumanMessage(content=m.content))
            elif m.role == "assistant":
                lc_messages.append(AIMessage(content=m.content))

        # 5. Build LangGraph initial state
        tenant_settings = tenant.settings or {}
        conv_state = conversation.state or {}
        task_state = conv_state.get("task_state", {})

        initial_state = {
            "tenant_id": str(tenant_id),
            "session_id": f"wa-{msg.customer_phone}",
            "tenant_config": tenant_settings,
            "messages": lc_messages,
            "memory": MemorySummary(),
            "understanding": None,
            "tool_results": [],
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

        # Resolve LLM router from app state or factory
        llm = getattr(app_state, "llm_router", None)
        if llm is None and self.settings:
            from app.llm.factory import create_llm_router
            llm = create_llm_router(self.settings)

        graph_config = {
            "configurable": {
                "session": self.session,
                "tenant_id": str(tenant_id),
                "tenant_config": tenant_settings,
                "embeddings": getattr(app_state, "embeddings", None),
                "vectors": getattr(app_state, "vectors", None),
                "llm": llm,
            },
            "recursion_limit": 5,
        }

        # 6. Execute Agent Graph
        final_state = dict(initial_state)
        try:
            async for event in graph.astream(initial_state, config=graph_config):
                for _, state_update in event.items():
                    if state_update:
                        final_state.update(state_update)
        except Exception as e:
            logger.error("whatsapp_agent_execution_failed", exc_info=True)
            reply_text = "I apologize, but I'm having a momentary issue. Please try sending your message again."
        else:
            # Format clean WhatsApp text from agent output blocks
            reply_text = self._format_whatsapp_reply(final_state)

        # 7. Persist assistant reply in database
        await self.repo.append_message(
            tenant_id=tenant_id,
            conversation_id=conversation.id,
            role="assistant",
            content=reply_text,
        )

        # Update persistent slot memory
        new_task_state = {
            "active_task": final_state.get("active_task"),
            "slot_state": final_state.get("slot_state", {}),
            "last_question": final_state.get("last_question"),
            "last_slot_asked": final_state.get("last_slot_asked"),
        }
        conversation.state = {**(conversation.state or {}), "task_state": new_task_state}
        await self.session.commit()

        # 8. Determine access token (tenant setting or fallback to environment setting)
        tenant_wa_cfg = tenant_settings.get("whatsapp", {})
        is_platform_number = bool(
            self.settings
            and (
                msg.phone_number_id == self.settings.meta_phone_number_id
                or tenant_wa_cfg.get("use_platform_default", False)
            )
        )
        if is_platform_number and self.settings and self.settings.meta_access_token:
            access_token = self.settings.meta_access_token
        else:
            access_token = (
                tenant_wa_cfg.get("access_token")
                or (self.settings.meta_access_token if self.settings else "")
            )

        if not access_token:
            logger.error("whatsapp_missing_access_token", extra={"tenant_id": str(tenant_id)})
            return WhatsAppDispatchResult(
                customer_phone=msg.customer_phone,
                reply_text=reply_text,
                delivered=False,
                status_code=500,
                error_detail="No Meta WhatsApp access token configured",
            )

        # 9. Send reply back to customer's WhatsApp
        delivered, error_detail, _ = await self.send_whatsapp_message(
            phone_number_id=msg.phone_number_id,
            to_phone=msg.customer_phone,
            text_body=reply_text,
            access_token=access_token,
        )

        return WhatsAppDispatchResult(
            customer_phone=msg.customer_phone,
            reply_text=reply_text,
            delivered=delivered,
            error_detail=error_detail,
        )

    # -------------------------------------------------------------------------
    # 4. Outbound Meta Graph API Call
    # -------------------------------------------------------------------------

    async def send_whatsapp_message(
        self,
        phone_number_id: str,
        to_phone: str,
        text_body: str | None = None,
        access_token: str = "",
        template_name: str | None = None,
        template_lang: str = "en_US",
    ) -> tuple[bool, str | None, dict[str, Any] | None]:
        """Call Meta Graph API v20.0 to deliver text or template message to a user's WhatsApp.

        Returns (True, None, raw_response) on success, or (False, error_detail, None) on failure.
        """
        clean_phone = "".join(c for c in to_phone if c.isdigit())
        target_phone = clean_phone or to_phone
        endpoint = f"{META_GRAPH_API_BASE_URL}/{phone_number_id}/messages"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        if template_name:
            outbound_req = WhatsAppOutboundRequest(
                to=target_phone,
                type="template",
                template=WhatsAppTemplateRequest(
                    name=template_name,
                    language=WhatsAppTemplateLanguage(code=template_lang),
                ),
            )
        else:
            outbound_req = WhatsAppOutboundRequest(
                to=target_phone,
                type="text",
                text=WhatsAppOutboundText(body=text_body or "Hello from Smart Agent AI!"),
            )

        payload = outbound_req.model_dump(mode="json", exclude_none=True)

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                res = await client.post(endpoint, headers=headers, json=payload)
                if res.status_code in (200, 201):
                    raw_data = {}
                    try:
                        raw_data = res.json()
                    except Exception:
                        pass
                    logger.info("whatsapp_message_accepted_by_meta", extra={"to": target_phone, "meta_response": raw_data})
                    return True, None, raw_data

                error_msg = f"HTTP {res.status_code}"
                try:
                    error_json = res.json()
                    error_obj = error_json.get("error", {})
                    raw_msg = error_obj.get("message") or res.text
                    details = error_obj.get("error_data", {}).get("details")
                    error_code = error_obj.get("code")
                    if error_code == 190 or "expired" in raw_msg.lower():
                        error_msg = "Meta Access Token has expired (temporary 24-hr token expired). Please generate a new Access Token in Meta Developer Portal (WhatsApp > API Setup)."
                    elif error_code == 131005:
                        error_msg = f"{raw_msg}: {details or 'Access denied'}. In Meta Sandbox mode, ensure your phone number is added to 'To' recipient list in WhatsApp > API Setup, and token has whatsapp_business_messaging permission."
                    elif details:
                        error_msg = f"{raw_msg} ({details})"
                    else:
                        error_msg = raw_msg
                except Exception:
                    error_msg = res.text

                logger.error(
                    "whatsapp_send_failed",
                    extra={"status_code": res.status_code, "response": res.text, "to": target_phone},
                )
                return False, error_msg, None
        except Exception as e:
            logger.error("whatsapp_send_exception", exc_info=True, extra={"to": target_phone})
            return False, str(e), None

    def _format_whatsapp_reply(self, final_state: dict[str, Any]) -> str:
        """Formats agent blocks into clean, readable WhatsApp text with bolding."""
        blocks = final_state.get("blocks", [])
        if not blocks:
            prose = final_state.get("final_response")
            if prose:
                return str(prose).strip()
            return "Thank you for reaching out! How can I assist you today?"

        lines = []
        for block in blocks:
            b_type = block.get("type")
            if b_type == "text":
                content = block.get("content", "").strip()
                if content:
                    lines.append(content)
            elif b_type in ("item_card", "product_card"):
                # Format product or item details cleanly for WhatsApp
                title = block.get("title") or block.get("name", "")
                price = block.get("price") or block.get("price_str")
                desc = block.get("description", "")
                card_text = f"*{title}*"
                if price:
                    card_text += f" - {price}"
                if desc:
                    card_text += f"\n{desc}"
                lines.append(card_text)

        reply = "\n\n".join(lines).strip()
        return reply or "I'm here to help! What can I assist you with?"

    # -------------------------------------------------------------------------
    # 5. Client Admin Workspace Settings
    # -------------------------------------------------------------------------

    async def fetch_meta_phone_details(self, phone_number_id: str, access_token: str) -> dict[str, Any] | None:
        """Fetch display phone number, verified business name, and quality rating from Meta Graph API."""
        try:
            url = f"{META_GRAPH_API_BASE_URL}/{phone_number_id}"
            headers = {"Authorization": f"Bearer {access_token}"}
            async with httpx.AsyncClient(timeout=6.0) as client:
                res = await client.get(url, headers=headers)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            logger.warning("failed_to_fetch_meta_phone_details", exc_info=True)
        return None

    async def get_tenant_whatsapp_config(
        self, tenant_id: uuid.UUID, base_url: str
    ) -> WhatsAppTenantConfigResponse:
        """Fetch tenant's WhatsApp configuration status and connection details."""
        if self.repo is None:
            raise RuntimeError("Repository session required")
        tenant = await self.repo.get_tenant_by_id(tenant_id)
        if tenant is None:
            raise NotFound("Tenant not found")

        settings_dict = tenant.settings or {}
        wa_cfg = settings_dict.get("whatsapp", {})

        # Tenant is only connected if they explicitly configured or connected their number
        is_connected = bool(wa_cfg.get("is_connected", False) and wa_cfg.get("phone_number_id"))
        is_enabled = wa_cfg.get("is_enabled", True) if is_connected else False

        phone_number_id = wa_cfg.get("phone_number_id") if is_connected else None
        is_platform_number = bool(
            self.settings
            and (
                phone_number_id == self.settings.meta_phone_number_id
                or wa_cfg.get("use_platform_default", False)
            )
        )
        if is_platform_number and self.settings and self.settings.meta_access_token:
            token = self.settings.meta_access_token
        else:
            token = wa_cfg.get("access_token") if is_connected else None
        has_token = bool(token and token.strip())
        preview = f"{token[:6]}...{token[-4:]}" if has_token and len(token) > 10 else None

        business_phone = wa_cfg.get("business_phone_number")
        verified_name = wa_cfg.get("verified_name")
        quality_rating = wa_cfg.get("quality_rating")

        # Auto-fetch real phone number and verified name from Meta if missing
        if is_connected and phone_number_id and token and not business_phone:
            meta_details = await self.fetch_meta_phone_details(phone_number_id, token)
            if meta_details:
                business_phone = meta_details.get("display_phone_number")
                verified_name = meta_details.get("verified_name")
                quality_rating = meta_details.get("quality_rating")
                wa_cfg["business_phone_number"] = business_phone
                wa_cfg["verified_name"] = verified_name
                wa_cfg["quality_rating"] = quality_rating
                settings_dict["whatsapp"] = wa_cfg
                tenant.settings = settings_dict
                if self.session:
                    await self.session.flush()

        verify_token = (
            wa_cfg.get("verify_token")
            or (self.settings.meta_verify_token if self.settings else None)
            or "smart_agent_verify_token_2026"
        )
        clean_base = base_url.rstrip("/")
        webhook_url = f"{clean_base}/api/v1/integrations/whatsapp/webhook"

        return WhatsAppTenantConfigResponse(
            is_connected=is_connected,
            is_enabled=is_enabled,
            phone_number_id=phone_number_id,
            business_phone_number=business_phone if is_connected else None,
            verified_name=verified_name if is_connected else None,
            quality_rating=quality_rating if is_connected else None,
            has_access_token=has_token,
            access_token_preview=preview,
            webhook_url=webhook_url,
            verify_token=verify_token,
        )

    async def update_tenant_whatsapp_config(
        self, tenant_id: uuid.UUID, payload: WhatsAppTenantConfigUpdateRequest, base_url: str
    ) -> WhatsAppTenantConfigResponse:
        """Update or connect tenant's WhatsApp credentials."""
        if self.repo is None or self.session is None:
            raise RuntimeError("Repository session required")
        tenant = await self.repo.get_tenant_by_id(tenant_id)
        if tenant is None:
            raise NotFound("Tenant not found")

        current_settings = dict(tenant.settings or {})
        current_wa = dict(current_settings.get("whatsapp", {}))

        clean_phone_id = payload.phone_number_id.strip()
        current_wa["phone_number_id"] = clean_phone_id
        current_wa["is_connected"] = True
        current_wa["is_enabled"] = payload.is_enabled
        if payload.business_phone_number is not None:
            current_wa["business_phone_number"] = payload.business_phone_number.strip()
        if payload.access_token and payload.access_token.strip():
            current_wa["access_token"] = payload.access_token.strip()

        current_settings["whatsapp"] = current_wa
        tenant.settings = current_settings
        await self.session.flush()

        return await self.get_tenant_whatsapp_config(tenant_id, base_url)

    async def disconnect_tenant_whatsapp(self, tenant_id: uuid.UUID) -> None:
        """Disconnect WhatsApp integration by clearing tenant WhatsApp settings."""
        if self.repo is None or self.session is None:
            raise RuntimeError("Repository session required")
        tenant = await self.repo.get_tenant_by_id(tenant_id)
        if tenant is None:
            raise NotFound("Tenant not found")

        current_settings = dict(tenant.settings or {})
        current_settings["whatsapp"] = {
            "is_connected": False,
            "is_enabled": False,
            "phone_number_id": None,
            "access_token": None,
            "business_phone_number": None,
        }
        tenant.settings = current_settings
        await self.session.flush()

    def get_meta_app_info(self) -> WhatsAppMetaAppInfoResponse:
        """Returns public Meta App ID and platform connection availability for front-end."""
        app_id = self.settings.meta_app_id if self.settings else None
        config_id = self.settings.meta_config_id if self.settings else None
        has_default = bool(self.settings and self.settings.meta_phone_number_id and self.settings.meta_access_token)
        phone = self.settings.meta_phone_number_id if (self.settings and has_default) else None
        return WhatsAppMetaAppInfoResponse(
            app_id=app_id,
            config_id=config_id,
            has_platform_default=has_default,
            platform_phone_number=phone,
        )

    async def quick_connect_tenant_whatsapp(
        self, tenant_id: uuid.UUID, base_url: str
    ) -> WhatsAppTenantConfigResponse:
        """Instantly activate tenant's WhatsApp AI using the verified platform connection."""
        if self.repo is None or self.session is None:
            raise RuntimeError("Repository session required")
        tenant = await self.repo.get_tenant_by_id(tenant_id)
        if tenant is None:
            raise NotFound("Tenant not found")
        if not self.settings or not self.settings.meta_phone_number_id or not self.settings.meta_access_token:
            raise ValidationFailed("Platform WhatsApp credentials not configured")

        current_settings = dict(tenant.settings or {})
        current_wa = dict(current_settings.get("whatsapp", {}))
        current_wa["is_connected"] = True
        current_wa["use_platform_default"] = True
        current_wa["phone_number_id"] = self.settings.meta_phone_number_id
        current_wa["access_token"] = self.settings.meta_access_token
        current_wa["is_enabled"] = True
        current_settings["whatsapp"] = current_wa
        tenant.settings = current_settings
        await self.session.flush()

        return await self.get_tenant_whatsapp_config(tenant_id, base_url)

    async def process_embedded_signup(
        self, tenant_id: uuid.UUID, payload: WhatsAppEmbeddedSignupRequest, base_url: str
    ) -> WhatsAppTenantConfigResponse:
        """Process Meta Embedded Signup authorization code, tokens, or WABA credentials."""
        if self.repo is None or self.session is None:
            raise RuntimeError("Repository session required")
        tenant = await self.repo.get_tenant_by_id(tenant_id)
        if tenant is None:
            raise NotFound("Tenant not found")

        access_token = payload.access_token
        phone_number_id = payload.phone_number_id

        # 1. Exchange OAuth code from FB.login if provided
        if payload.code and not access_token and self.settings:
            app_id = self.settings.meta_app_id
            app_secret = self.settings.meta_app_secret
            if app_id and app_secret:
                token_url = f"{META_GRAPH_API_BASE_URL}/oauth/access_token"
                params = {
                    "client_id": app_id,
                    "client_secret": app_secret,
                    "code": payload.code,
                }
                try:
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        resp = await client.get(token_url, params=params)
                        if resp.status_code == 200:
                            token_data = resp.json()
                            access_token = token_data.get("access_token")
                except Exception:
                    logger.error("meta_code_exchange_failed", exc_info=True)

        # 2. Auto-subscribe WABA to our app webhook so user never configures webhooks manually
        if payload.waba_id and access_token:
            sub_url = f"{META_GRAPH_API_BASE_URL}/{payload.waba_id}/subscribed_apps"
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    await client.post(sub_url, headers={"Authorization": f"Bearer {access_token}"})
            except Exception:
                pass

        if not phone_number_id and self.settings:
            phone_number_id = self.settings.meta_phone_number_id
        if not access_token and self.settings:
            access_token = self.settings.meta_access_token

        if not phone_number_id or not access_token:
            raise ValidationFailed("Could not obtain Phone Number ID or Access Token from Meta Embedded Signup")

        current_settings = dict(tenant.settings or {})
        current_wa = dict(current_settings.get("whatsapp", {}))
        current_wa["is_connected"] = True
        current_wa["phone_number_id"] = phone_number_id
        current_wa["access_token"] = access_token
        current_wa["is_enabled"] = True
        if payload.business_phone_number:
            current_wa["business_phone_number"] = payload.business_phone_number
        if payload.waba_id:
            current_wa["waba_id"] = payload.waba_id

        current_settings["whatsapp"] = current_wa
        tenant.settings = current_settings
        await self.session.flush()

        return await self.get_tenant_whatsapp_config(tenant_id, base_url)


