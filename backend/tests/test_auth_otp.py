"""Unit tests for Resend OTP signup verification and duplicate email handling."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import re
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.errors import Conflict, RateLimited, ValidationFailed
from app.features.auth import service as auth_service_mod
from app.features.auth.service import AuthService
from app.integrations.email import render_password_reset_email, render_signup_otp_email


def test_otp_email_template_is_clean_and_human():
    subject, html_body, text_body = render_signup_otp_email(
        code="482913",
        recipient_email="founder@company.com",
        ttl_minutes=10,
    )
    assert "482913" in subject
    assert "482913" in html_body
    assert "482913" in text_body
    assert "founder@company.com" in html_body
    assert "linear-gradient" not in html_body


@pytest.mark.asyncio
async def test_request_and_verify_signup_otp_success(monkeypatch, settings, kv):
    captured: dict[str, str] = {}

    async def fake_send_email(*, api_key, from_email, to_email, subject, html_body, text_body):
        captured["to"] = to_email
        captured["subject"] = subject
        captured["text"] = text_body

    monkeypatch.setattr(auth_service_mod, "send_email", fake_send_email)

    repo = AsyncMock()
    repo.get_user_by_email = AsyncMock(return_value=None)
    repo.get_tenant_by_slug = AsyncMock(return_value=None)
    repo.get_vertical_pack_definition = AsyncMock(return_value={})
    repo.create_tenant = AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4()))
    repo.create_user = AsyncMock(
        return_value=SimpleNamespace(
            id=uuid.uuid4(),
            email="owner@company.com",
            is_internal_admin=False,
        )
    )
    repo.create_membership = AsyncMock()
    repo.create_refresh_token = AsyncMock()

    svc = AuthService(session=AsyncMock(), repo=repo)
    otp_meta = await svc.request_signup_otp(
        settings=settings.model_copy(update={"resend_key": "re_test_123"}),
        kv=kv,
        email="Owner@Company.com",
        password="supersecurepassword123",
        tenant_name="Company",
        accepted_terms=True,
    )
    assert otp_meta["email"] == "owner@company.com"
    assert captured["to"] == "owner@company.com"

    m = re.search(r"(\d{6})", captured["subject"])
    assert m is not None
    code = m.group(1)

    # Wrong code increments attempts without deleting challenge
    with pytest.raises(ValidationFailed):
        await svc.verify_signup_otp(
            settings=settings,
            kv=kv,
            email="owner@company.com",
            code="000000" if code != "000000" else "111111",
        )

    # Valid code creates tenant + user and returns session
    auth_res = await svc.verify_signup_otp(
        settings=settings,
        kv=kv,
        email="owner@company.com",
        code=code,
    )
    assert auth_res.access_token
    assert auth_res.claims.email == "owner@company.com"
    repo.create_user.assert_awaited_once()
    repo.create_tenant.assert_awaited_once()


@pytest.mark.asyncio
async def test_duplicate_email_on_signup_raises_conflict_not_bad_credentials(settings, kv):
    repo = AsyncMock()
    repo.get_user_by_email = AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4()))

    svc = AuthService(session=AsyncMock(), repo=repo)
    with pytest.raises(Conflict) as exc_info:
        await svc.request_signup_otp(
            settings=settings.model_copy(update={"resend_key": "re_test_123"}),
            kv=kv,
            email="existing@company.com",
            password="supersecurepassword123",
            tenant_name="Company",
            accepted_terms=True,
        )
    assert "already exists" in exc_info.value.detail

    with pytest.raises(Conflict):
        await svc.signup(
            settings=settings,
            kv=kv,
            email="existing@company.com",
            password="supersecurepassword123",
            tenant_name="Company",
            accepted_terms=True,
        )


@pytest.mark.asyncio
async def test_otp_resend_cooldown_enforced(monkeypatch, settings, kv):
    async def fake_send_email(**kwargs):
        return None

    monkeypatch.setattr(auth_service_mod, "send_email", fake_send_email)

    repo = AsyncMock()
    repo.get_user_by_email = AsyncMock(return_value=None)
    svc = AuthService(session=AsyncMock(), repo=repo)
    cfg = settings.model_copy(update={"resend_key": "re_test_123", "otp_resend_cooldown_seconds": 60})

    await svc.request_signup_otp(
        settings=cfg,
        kv=kv,
        email="new@company.com",
        password="supersecurepassword123",
        tenant_name="New Co",
        accepted_terms=True,
    )
    with pytest.raises(RateLimited):
        await svc.request_signup_otp(
            settings=cfg,
            kv=kv,
            email="new@company.com",
            password="supersecurepassword123",
            tenant_name="New Co",
            accepted_terms=True,
        )


@pytest.mark.asyncio
async def test_forgot_password_enumeration_safe_and_ignores_untrusted_origin(monkeypatch, settings, kv):
    sent: list[dict[str, str]] = []

    async def fake_send_email(*, api_key, from_email, to_email, subject, html_body, text_body):
        sent.append({"to": to_email, "text": text_body})

    monkeypatch.setattr(auth_service_mod, "send_email", fake_send_email)

    repo = AsyncMock()
    repo.get_user_by_email = AsyncMock(return_value=None)
    svc = AuthService(session=AsyncMock(), repo=repo)
    cfg = settings.model_copy(update={"resend_key": "re_test_123", "app_base_url": "http://localhost:3000"})

    # Unknown email completes cleanly without sending email or raising
    await svc.request_password_reset(
        settings=cfg,
        kv=kv,
        email="nobody@company.com",
        frontend_origin="https://evil.example",
    )
    assert sent == []

    # Active user gets email linking ONLY to trusted app_base_url (not evil origin)
    uid = uuid.uuid4()
    repo.get_user_by_email = AsyncMock(
        return_value=SimpleNamespace(id=uid, email="user@company.com", is_active=True)
    )
    repo.invalidate_user_password_resets = AsyncMock()
    repo.create_password_reset = AsyncMock()

    await svc.request_password_reset(
        settings=cfg,
        kv=kv,
        email="user@company.com",
        frontend_origin="https://evil.example",
    )
    assert len(sent) == 1
    assert "http://localhost:3000/reset-password?token=" in sent[0]["text"]
    assert "evil.example" not in sent[0]["text"]


@pytest.mark.asyncio
async def test_reset_password_consumes_token_revokes_sessions_and_blocks_replay(monkeypatch, settings, kv):
    sent: list[str] = []

    async def fake_send_email(*, api_key, from_email, to_email, subject, html_body, text_body):
        sent.append(text_body)

    monkeypatch.setattr(auth_service_mod, "send_email", fake_send_email)

    uid = uuid.uuid4()
    stored_reqs: dict[str, SimpleNamespace] = {}

    async def fake_create_reset(user_id, token_hash, expires_at):
        req = SimpleNamespace(
            id=uuid.uuid4(),
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
            used_at=None,
        )
        stored_reqs[token_hash] = req
        return req

    async def fake_get_reset(token_hash):
        return stored_reqs.get(token_hash)

    async def fake_mark_used(req):
        req.used_at = datetime.now(UTC)

    repo = AsyncMock()
    repo.get_user_by_email = AsyncMock(
        return_value=SimpleNamespace(id=uid, email="user@company.com", is_active=True)
    )
    repo.get_user_by_id = AsyncMock(
        return_value=SimpleNamespace(id=uid, email="user@company.com", is_active=True)
    )
    repo.invalidate_user_password_resets = AsyncMock()
    repo.create_password_reset = AsyncMock(side_effect=fake_create_reset)
    repo.get_password_reset = AsyncMock(side_effect=fake_get_reset)
    repo.mark_password_reset_used = AsyncMock(side_effect=fake_mark_used)
    repo.update_password = AsyncMock()
    repo.revoke_all_user_tokens = AsyncMock()

    svc = AuthService(session=AsyncMock(), repo=repo)
    cfg = settings.model_copy(update={"resend_key": "re_test_123"})

    await svc.request_password_reset(settings=cfg, kv=kv, email="user@company.com")
    m = re.search(r"/reset-password\?token=([^\s]+)", sent[0])
    assert m is not None
    raw_token = m.group(1)

    await svc.reset_password(settings=cfg, token=raw_token, new_password="new-strong-password-123")
    repo.update_password.assert_awaited_once()
    repo.revoke_all_user_tokens.assert_awaited_once_with(uid)

    # Replay of same single-use token is rejected
    with pytest.raises(ValidationFailed):
        await svc.reset_password(settings=cfg, token=raw_token, new_password="another-password-123")

    # Expired token is rejected
    expired_hash = auth_service_mod.AuthService._hash_reset_token(cfg, "expired-token-123456")
    stored_reqs[expired_hash] = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=uid,
        token_hash=expired_hash,
        expires_at=datetime.now(UTC) - timedelta(minutes=1),
        used_at=None,
    )
    with pytest.raises(ValidationFailed):
        await svc.reset_password(
            settings=cfg,
            token="expired-token-123456",
            new_password="another-password-123",
        )


def test_reset_password_email_template_is_clean():
    subject, html_body, text_body = render_password_reset_email(
        reset_url="http://localhost:3000/reset-password?token=abc123",
        recipient_email="user@company.com",
        ttl_minutes=15,
    )
    assert "Reset your Vovrik AI password" == subject
    assert "http://localhost:3000/reset-password?token=abc123" in html_body
    assert "15 minutes" in text_body
    assert "linear-gradient" not in html_body
