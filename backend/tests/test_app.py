"""App-level tests that need no database: health, middleware, error contract.

Startup touches the database, so the client fixture swaps in a lifespan that
only wires the KV store and the tracer. Everything under test here is HTTP
shape, not persistence.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.errors import InvalidApiKey, ValidationFailed, problem_response
from app.integrations.kv import MemoryKvStore, RateLimiter
from app.integrations.tracing import NoopTracer
from app.main import _install_exception_handlers, create_app
from app.models.tenant import Tenant
from app.schemas.widget import widget_config_from_tenant


@asynccontextmanager
async def _lifespan_without_db(app: FastAPI) -> AsyncIterator[None]:
    app.state.kv = MemoryKvStore()
    app.state.rate_limiter = RateLimiter(app.state.kv)
    app.state.tracer = NoopTracer()
    yield
    await app.state.kv.close()


@pytest.fixture
def client(settings) -> Iterator[TestClient]:
    app = create_app(settings)
    app.router.lifespan_context = _lifespan_without_db
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


class StrictBody(BaseModel):
    name: str
    count: int


@pytest.fixture
def error_app() -> TestClient:
    """A bare app carrying only the exception handlers.

    Lets the error contract be tested without arranging for a real failure
    inside a route that also needs a database.
    """
    app = FastAPI()
    _install_exception_handlers(app)

    @app.get("/boom")
    async def boom() -> None:
        raise InvalidApiKey("widget key is not valid")

    @app.post("/invalid")
    async def invalid(payload: StrictBody) -> None:
        return payload

    @app.get("/explode")
    async def explode() -> None:
        raise RuntimeError("a bug")

    return TestClient(app, raise_server_exceptions=False)


# --- ops --------------------------------------------------------------------


def test_live_is_always_ok(client: TestClient) -> None:
    """Liveness must not depend on the database.

    If it did, a database blip would make the orchestrator restart healthy pods
    and turn a small problem into an outage.
    """
    assert client.get("/health/live").json() == {"status": "ok"}


def test_every_response_carries_a_request_id(client: TestClient) -> None:
    assert client.get("/health/live").headers["X-Request-Id"]


def test_an_incoming_request_id_is_adopted(client: TestClient) -> None:
    """One id spans the request across proxies."""
    response = client.get("/health/live", headers={"X-Request-Id": "trace-from-edge"})
    assert response.headers["X-Request-Id"] == "trace-from-edge"


def test_a_generated_request_id_is_bounded(client: TestClient) -> None:
    """An unbounded inbound id would be logged verbatim, so we replace it."""
    response = client.get("/health/live", headers={"X-Request-Id": "x" * 500})
    assert len(response.headers["X-Request-Id"]) < 200


def test_ready_reports_which_kv_backend_is_live(client: TestClient) -> None:
    """Makes 'no Redis in development' visible instead of silent."""
    response = client.get("/health/ready")
    assert response.status_code == 503  # db is unreachable in this fixture
    assert response.json()["checks"]["kv"] == {"ok": True, "detail": "memory"}


def test_ready_reports_the_llm_provider(client: TestClient) -> None:
    body = client.get("/health/ready").json()
    assert body["checks"]["llm"]["ok"] is True
    assert "groq" in body["checks"]["llm"]["detail"]


def test_metrics_is_prometheus_text(client: TestClient) -> None:
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]


# --- error contract ---------------------------------------------------------


def test_app_errors_become_problem_json(error_app: TestClient) -> None:
    """RFC 9457 with a stable machine code."""
    response = error_app.get("/boom")
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == "invalid_key"
    assert body["status"] == 401
    assert body["detail"] == "widget key is not valid"
    assert body["trace_id"]


def test_validation_errors_are_flattened(error_app: TestClient) -> None:
    """`errors: [{field, message}]`.

    The frontend should not have to walk pydantic's nested loc/msg/type shape.
    """
    response = error_app.post("/invalid", json={"name": "x", "count": "not-a-number"})
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    # pydantic appends a parsing hint; assert on the shape, not the prose.
    errors = response.json()["errors"]
    assert [error["field"] for error in errors] == ["body.count"]
    assert "integer" in errors[0]["message"]


def test_unhandled_exceptions_do_not_leak_internals(error_app: TestClient) -> None:
    """A bug becomes a generic 500.

    The stack trace goes to the log, not to the caller.
    """
    response = error_app.get("/explode")
    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"
    assert "a bug" not in response.text


def test_problem_response_carries_field_errors() -> None:
    error = ValidationFailed("bad", extra=[{"field": "email", "message": "required"}])
    body = problem_response(error, "req-1").body.decode()
    assert "email" in body
    assert "req-1" in body


# --- widget schemas ---------------------------------------------------------


def test_widget_config_falls_back_when_a_tenant_configured_nothing() -> None:
    """A tenant with an empty settings blob still gets a working widget."""
    tenant = Tenant(
        id=uuid.uuid4(), slug="new", name="New Tenant",
        vertical_pack_slug="sales", settings={},
    )
    config = widget_config_from_tenant(tenant)
    assert config.greeting
    assert config.chips == []
    assert config.branding == {}
    assert config.retention_notice


def test_widget_config_reads_branding_and_chips() -> None:
    tenant = Tenant(
        id=uuid.uuid4(), slug="acme", name="Acme", vertical_pack_slug="sales",
        settings={
            "branding": {"primary": "#0af"},
            "greeting": "Ask us about parts",
            "chips": [{"id": "warranty", "label": "Warranty?"}],
            "feedback_tags": ["wrong", "helpful"],
        },
    )
    config = widget_config_from_tenant(tenant)
    assert config.greeting == "Ask us about parts"
    assert config.branding["primary"] == "#0af"
    assert config.chips[0].id == "warranty"
    assert config.feedback.tags == ["wrong", "helpful"]


def test_malformed_chips_are_skipped_not_fatal() -> None:
    """One bad chip in the settings blob must not break the widget."""
    tenant = Tenant(
        id=uuid.uuid4(), slug="acme", name="Acme", vertical_pack_slug="sales",
        settings={"chips": [{"no_label": True}, "garbage", {"id": "a", "label": "Ok"}]},
    )
    assert [chip.id for chip in widget_config_from_tenant(tenant).chips] == ["a"]


def test_cors_is_strict_on_admin_and_open_for_widget_preflight(client: TestClient) -> None:
    admin_ok = client.options(
        "/v1/auth/login",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"},
    )
    assert admin_ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert admin_ok.headers.get("access-control-allow-credentials") == "true"

    admin_bad = client.options(
        "/v1/auth/login",
        headers={"Origin": "https://evil.example.com", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in admin_bad.headers

    widget_preflight = client.options(
        "/v1/widget/session",
        headers={"Origin": "https://client-event.com", "Access-Control-Request-Method": "POST"},
    )
    assert widget_preflight.headers.get("access-control-allow-origin") == "https://client-event.com"
    assert "access-control-allow-credentials" not in widget_preflight.headers


def test_teaser_uses_tenant_greeting_or_page_context() -> None:
    from app.features.chat.schemas import TeaserRequest
    from app.features.chat.service import ChatService

    service = ChatService(None)  # type: ignore[arg-type]
    tenant = Tenant(
        id=uuid.uuid4(),
        slug="event-demo",
        name="City Fest",
        vertical_pack_slug="sales",
        settings={"business_name": "City Fest"},
    )
    resp = service.build_teaser(tenant, TeaserRequest(section="Nearby Stays"))
    assert "Nearby Stays" in resp.text
    assert "City Fest" in resp.text


@pytest.mark.asyncio
async def test_ontology_extraction_respects_tpm_budget_and_retries() -> None:
    from unittest.mock import MagicMock
    from app.features.knowledge.service import (
        EXTRACTION_CHAR_BUDGET,
        EXTRACTION_RETRY_CHAR_BUDGET,
        _build_budgeted_prompt_text,
        _extract_ontology_with_budget,
    )

    sections = [("HOMEPAGE", "A" * 20_000), ("PAGE (/schedule)", "B" * 20_000), ("PAGE (/nearby)", "C" * 20_000)]
    budgeted = _build_budgeted_prompt_text(sections)
    assert len(budgeted) <= EXTRACTION_CHAR_BUDGET
    assert "HOMEPAGE:" in budgeted
    assert "PAGE (/schedule):" in budgeted
    assert "PAGE (/nearby):" in budgeted

    calls: list[tuple[str, int]] = []

    class FakeLLM:
        async def complete(self, messages, *, tier, **kwargs):
            calls.append((tier, len(messages[1].content)))
            if len(calls) == 1:
                raise RuntimeError("413 Request too large")
            res = MagicMock()
            res.json = MagicMock(return_value={"business_name": "Golden Pagoda"})
            return res

    out = await _extract_ontology_with_budget(FakeLLM(), "sys", sections, tier="strong")  # type: ignore[arg-type]
    assert out["business_name"] == "Golden Pagoda"
    assert calls[0][0] == "strong"
    assert calls[1][0] == "fast"
    assert calls[1][1] <= EXTRACTION_RETRY_CHAR_BUDGET + 20
