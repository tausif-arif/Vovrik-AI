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


@pytest.mark.asyncio
async def test_send_whatsapp_message_template_construction(settings: Settings, monkeypatch):
    """Verify send_whatsapp_message constructs Meta's exact template JSON payload."""
    import httpx

    captured_req = {}

    class DummyClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, headers=None, json=None):
            captured_req["url"] = url
            captured_req["headers"] = headers
            captured_req["json"] = json

            class DummyResponse:
                status_code = 200
                text = '{"messages":[{"id":"wamid.123"}]}'

                def json(self):
                    return {"messages": [{"id": "wamid.123"}]}

            return DummyResponse()

    monkeypatch.setattr("httpx.AsyncClient", lambda *args, **kwargs: DummyClient())

    service = WhatsAppService(session=None, settings=settings)
    success, error, data = await service.send_whatsapp_message(
        phone_number_id="1226706330525350",
        to_phone="919876543210",
        template_name="hello_world",
        access_token="test_meta_token_123",
    )
    assert success is True
    assert error is None
    assert captured_req["url"] == "https://graph.facebook.com/v20.0/1226706330525350/messages"
    assert captured_req["headers"]["Authorization"] == "Bearer test_meta_token_123"
    assert captured_req["json"] == {
        "messaging_product": "whatsapp",
        "to": "919876543210",
        "type": "template",
        "template": {
            "name": "hello_world",
            "language": {
                "code": "en_US",
            },
        },
    }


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


@pytest.mark.asyncio
async def test_whatsapp_disconnect_state_isolated(settings: Settings, monkeypatch):
    """Verify disconnecting tenant sets is_connected=False even if platform has default env."""
    test_settings = settings.model_copy(update={
        "meta_phone_number_id": "platform_default_phone_123",
        "meta_access_token": "platform_default_token_456",
    })

    tenant_settings = {
        "whatsapp": {
            "is_connected": True,
            "phone_number_id": "tenant_custom_1122",
            "access_token": "tenant_custom_token",
            "is_enabled": True,
        }
    }

    class DummyTenant:
        def __init__(self):
            self.settings = dict(tenant_settings)

    tenant_obj = DummyTenant()

    class DummyRepo:
        async def get_tenant_by_id(self, tid):
            return tenant_obj

    class DummySession:
        async def flush(self):
            pass

    service = WhatsAppService(session=DummySession(), settings=test_settings)
    service.repo = DummyRepo()

    # 1. Connected state
    cfg = await service.get_tenant_whatsapp_config(uuid.uuid4(), "http://localhost:8000")
    assert cfg.is_connected is True
    assert cfg.phone_number_id == "tenant_custom_1122"

    # 2. Disconnect
    await service.disconnect_tenant_whatsapp(uuid.uuid4())
    cfg_after = await service.get_tenant_whatsapp_config(uuid.uuid4(), "http://localhost:8000")
    assert cfg_after.is_connected is False
    assert cfg_after.phone_number_id is None

