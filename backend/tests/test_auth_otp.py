"""Unit tests for Resend OTP signup verification and duplicate email handling."""

from __future__ import annotations

import re
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.errors import Conflict, RateLimited, ValidationFailed
from app.features.auth import service as auth_service_mod
from app.features.auth.service import AuthService
from app.integrations.email import render_signup_otp_email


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
