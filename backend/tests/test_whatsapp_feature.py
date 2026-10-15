"""Unit and integration tests for the WhatsApp integration feature."""

from __future__ import annotations

import hashlib
import hmac
import uuid
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.errors import Forbidden, ValidationFailed
from app.features.whatsapp.models import WHATSAPP_CHANNEL
from app.features.whatsapp.repository import WhatsAppRepository
from app.features.whatsapp.schemas import (
    WhatsAppChange,
    WhatsAppContact,
    WhatsAppContactProfile,
    WhatsAppEntry,
    WhatsAppMessageItem,
    WhatsAppMetadata,
    WhatsAppTextMessage,
    WhatsAppValue,
    WhatsAppWebhookPayload,
)
from app.features.whatsapp.service import WhatsAppService
from app.main import create_app


def test_whatsapp_schemas_parsing(settings: Settings):
    """Verify that Meta's incoming WhatsApp webhook payload is parsed cleanly."""
    raw_payload = WhatsAppWebhookPayload(
        entry=[
            WhatsAppEntry(
                id="entry-1",
                changes=[
                    WhatsAppChange(
                        value=WhatsAppValue(
                            metadata=WhatsAppMetadata(
                                display_phone_number="15550001",
                                phone_number_id="phone-id-123",
                            ),
                            contacts=[
                                WhatsAppContact(
                                    wa_id="14155552671",
                                    profile=WhatsAppContactProfile(name="Alex Smith"),
                                )
                            ],
                            messages=[
                                WhatsAppMessageItem(
                                    id="wamid.HBgM123456",
                                    from_="14155552671",
                                    timestamp="1728500000",
                                    type="text",
                                    text=WhatsAppTextMessage(body="Do you have size 10 shoes?"),
                                )
                            ],
                        )
                    )
                ],
            )
        ]
    )

    service = WhatsAppService(session=None, settings=settings)
    parsed = service.parse_webhook_messages(raw_payload)

    assert len(parsed) == 1
    assert parsed[0].customer_phone == "14155552671"
    assert parsed[0].customer_name == "Alex Smith"
    assert parsed[0].message_text == "Do you have size 10 shoes?"
    assert parsed[0].phone_number_id == "phone-id-123"
    assert parsed[0].message_id == "wamid.HBgM123456"


def test_whatsapp_handshake_verification(settings: Settings):
    """Test verification challenge handshake with valid and invalid tokens."""
    test_settings = settings.model_copy(update={"meta_verify_token": "test_secret_verify_token_123"})
    service = WhatsAppService(session=None, settings=test_settings)

    # 1. Valid handshake returns challenge
    res = service.verify_handshake(
        mode="subscribe",
        verify_token="test_secret_verify_token_123",
        challenge="11559955",
    )
    assert res == "11559955"

    # 2. Invalid token raises Forbidden (403)
    with pytest.raises(Forbidden):
        service.verify_handshake(
            mode="subscribe",
            verify_token="wrong_token",
            challenge="11559955",
        )

    # 3. Invalid mode raises ValidationFailed (400)
    with pytest.raises(ValidationFailed):
        service.verify_handshake(
            mode="publish",
            verify_token="test_secret_verify_token_123",
            challenge="11559955",
        )


def test_whatsapp_hmac_signature_verification(settings: Settings):
    """Verify HMAC-SHA256 signature checking against app secret."""
    app_secret = "meta_app_secret_998877"
    test_settings = settings.model_copy(update={"meta_app_secret": app_secret})
    service = WhatsAppService(session=None, settings=test_settings)

    body = b'{"object":"whatsapp_business_account"}'
    valid_sig = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()

    # Valid signature
    assert service.verify_signature(body, f"sha256={valid_sig}") is True

    # Tampered body
    assert service.verify_signature(b'tampered body', f"sha256={valid_sig}") is False

    # Missing sha256= prefix
    assert service.verify_signature(body, valid_sig) is False


@pytest.mark.asyncio
async def test_whatsapp_webhook_http_endpoints(settings: Settings):
    """Test HTTP GET handshake endpoint returns plain text challenge."""
    from app.api.deps import get_settings_dep

    test_settings = settings.model_copy(update={"meta_verify_token": "webhook_token_abc123"})
    app = create_app(test_settings)
    app.dependency_overrides[get_settings_dep] = lambda: test_settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Valid challenge
        resp = await client.get(
            "/api/v1/integrations/whatsapp/webhook",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "webhook_token_abc123",
                "hub.challenge": "998877",
            },
        )
        assert resp.status_code == 200
        assert resp.text == "998877"

        # Invalid token
        resp_invalid = await client.get(
            "/api/v1/integrations/whatsapp/webhook",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "wrong_token",
                "hub.challenge": "998877",
            },
        )
        assert resp_invalid.status_code == 403

        # Invalid to_phone placeholder "string"
        resp_bad_phone = await client.post(
            "/api/v1/integrations/whatsapp/test-send",
            json={"to_phone": "string", "message": "Test"},
        )
        assert resp_bad_phone.status_code == 400
        assert "Invalid 'to_phone'" in resp_bad_phone.json()["detail"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_whatsapp_repository_conversation(db_session: AsyncSession, make_tenant):
    """Test database conversation creation and message sequence for WhatsApp channels."""
    tenant = await make_tenant(name="WhatsApp Test Tenant", slug="whatsapp-test-tenant")
    repo = WhatsAppRepository(db_session)

    customer_phone = "14155550199"

    # 1. Create conversation
    conv = await repo.get_or_create_conversation(
        tenant_id=tenant.id,
        customer_phone=customer_phone,
        customer_name="John Runner",
    )
    assert conv.id is not None
    assert conv.channel == WHATSAPP_CHANNEL
    assert conv.session_id == f"wa-{customer_phone}"

    # 2. Append messages
    msg1 = await repo.append_message(
        tenant_id=tenant.id,
        conversation_id=conv.id,
        role="user",
        content="Where is my bib number?",
    )
    assert msg1.seq == 1

    msg2 = await repo.append_message(
        tenant_id=tenant.id,
        conversation_id=conv.id,
        role="assistant",
        content="Your bib number is #402.",
    )
    assert msg2.seq == 2

    # 3. Fetch recent history
    history = await repo.get_recent_messages(tenant_id=tenant.id, conversation_id=conv.id, limit=5)
    assert len(history) == 2
    assert history[0].content == "Where is my bib number?"
    assert history[1].content == "Your bib number is #402."
