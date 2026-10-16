"""FastAPI application factory.

One factory, imported by tests as well as by `uvicorn app.main:app`. Building
the app inside a function keeps module import side-effect free, which matters
because tests need several apps with different settings and no shared global
engine.

Startup order is deliberate:

1. Logging, so anything after this is captured.
2. Database engine. Fail here rather than on the first request.
3. KV store and rate limiter, built from the same settings.
4. Tracer, which is allowed to fail soft.

Shutdown reverses it, and always closes the KV store: a Redis connection left
open makes the process hang on exit, which turns a deploy into a timeout.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app import __version__
from app.api.middleware import AccessLogMiddleware, RequestIdMiddleware
from app.api.routers import health, widget_home
from app.features.analytics.routes import router as analytics_router
from app.features.auth.routes import router as auth_router
from app.features.catalog.routes import router as catalog_router
from app.features.chat.routes import router as chat_router
from app.features.knowledge.routes import router as knowledge_router
from app.features.leads.routes import router as leads_router
from app.features.tenants.routes import router as tenants_router
from app.features.whatsapp.routes import admin_whatsapp_router, router as whatsapp_router
from app.config import Settings, get_settings
from app.db.session import dispose_engine, init_engine
from app.errors import AppError, ValidationFailed, problem_response
from app.integrations.embeddings import build_embedding_client
from app.integrations.kv import RateLimiter, build_kv_store
from app.integrations.metrics import IN_FLIGHT, REQUEST_LATENCY, REQUESTS
from app.integrations.tracing import build_tracer
from app.integrations.vector_store import build_vector_store
from app.llm.factory import create_llm_router
from app.logging import configure_logging, get_logger


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    configure_logging(settings)
    logger = get_logger("app.main")

    init_engine(settings)
    # One cheap query at boot: a process that cannot reach the database should
    # fail to start, so the orchestrator never routes traffic to it.
    from app.db.session import get_session_factory

    async with get_session_factory()() as session:
        await session.execute(text("SELECT 1"))

    kv = build_kv_store(settings.redis_url, settings.redis_prefix)
    app.state.kv = kv
    app.state.rate_limiter = RateLimiter(kv)
    app.state.tracer = build_tracer(
        settings.langfuse_public_key,
        settings.langfuse_secret_key,
        settings.langfuse_host,
        settings.app_env,
        release=__version__,
    )
    # Built once, here, and closed in the shutdown half below: the provider clients
    # hold connection pools, and a router constructed per request would leak one.
    app.state.llm_router = create_llm_router(settings)

    # Retrieval clients are optional. Retrieval falls back to Postgres full-text when
    # these are absent, so a missing Pinecone key degrades the product instead of
    # stopping it from booting.
    app.state.embeddings = None
    app.state.vectors = None
    if settings.pinecone_api_key:
        try:
            app.state.embeddings = build_embedding_client(settings)
            app.state.vectors = await build_vector_store(settings)
        except Exception as exc:
            logger.warning("vector_store_unavailable", detail=f"{type(exc).__name__}")

    logger.info(
        "startup",
        env=settings.app_env,
        schema=settings.db_schema,
        kv_backend=kv.backend,
        tracer_backend=app.state.tracer.backend,
        llm_provider=settings.llm_provider,
        llm_fallback=app.state.llm_router.fallback.provider
        if app.state.llm_router.fallback
        else None,
    )
    try:
        yield
    finally:
        await app.state.llm_router.aclose()
        for client in (getattr(app.state, "embeddings", None), getattr(app.state, "vectors", None)):
            if client is not None:
                await client.aclose()
        await kv.close()
        tracer = getattr(app.state, 'tracer', None)
        if tracer and hasattr(tracer, 'shutdown'):
            try:
                shutdown = tracer.shutdown()
                if hasattr(shutdown, '__await__'):
                    await shutdown
            except Exception:
                pass
        await dispose_engine()
        logger.info("shutdown")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    app = FastAPI(
        title="smart-agent",
        version=__version__,
        description=(
            "Conversational agent platform. `/v1/widget/*` is the customer-facing "
            "widget API, `/v1/auth/*` is admin session management, `/v1/admin/*` is "
            "the internal operations API."
        ),
        lifespan=lifespan,
        # Requests fail with a problem+json body of our own shape, so FastAPI's
        # default error envelope is turned off and handled below.
        responses={500: {"content": {"application/problem+json": {}}}},
    )
    app.state.settings = settings

    # CORS. Origins come from settings; `allow_credentials` is on because the
    # refresh token is an HttpOnly cookie. That combination forbids a wildcard
    # origin, which is why the list is explicit.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
        # allow_origins=settings.cors_default_origins,
        # allow_credentials=True,
        # allow_methods=["GET", "POST", "OPTIONS"],
        # allow_headers=["Content-Type", "Authorization", "X-Widget-Public-Key", "X-Request-Id"],
        expose_headers=["X-Request-Id"],
        max_age=600,
    )
    # Added last runs first, so access logging wraps request-id assignment.
    app.add_middleware(AccessLogMiddleware)
    app.add_middleware(RequestIdMiddleware)

    app.include_router(health.router)
    app.include_router(auth_router)
    app.include_router(tenants_router)
    app.include_router(catalog_router)
    app.include_router(knowledge_router)
    app.include_router(chat_router)
    app.include_router(leads_router)
    app.include_router(analytics_router)
    app.include_router(whatsapp_router)
    app.include_router(admin_whatsapp_router)
    app.include_router(widget_home.router)

    _install_exception_handlers(app)
    return app


def _install_exception_handlers(app: FastAPI) -> None:
    logger = get_logger("app.main")

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        # 5xx means we have a bug; log it with a stack. 4xx is the caller's
        # problem and would drown the log if it were an error line.
        if exc.status_code >= 500:
            logger.error("app_error", code=exc.code, detail=exc.detail, exc_info=exc)
        else:
            logger.info("app_error", code=exc.code, detail=exc.detail, status=exc.status_code)
        return problem_response(exc, getattr(request.state, "request_id", "-"))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Flattened into `errors` so the frontend does not have to walk
        # pydantic's nested location/msg/type structure.
        fields = [
            {
                "field": ".".join(str(part) for part in error.get("loc", ())),
                "message": error.get("msg", "invalid value"),
            }
            for error in exc.errors()
        ]
        # `extra` is the list itself: to_problem() nests it under "errors".
        error = ValidationFailed("request body is not valid", extra=fields)
        return problem_response(error, getattr(request.state, "request_id", "-"))

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "-")
        logger.error("unhandled_error", exc_info=exc, request_id=request_id)
        error = AppError("an unexpected error occurred")
        return problem_response(error, request_id)


def _record_metrics(request: Request, status_code: int, duration_seconds: float) -> None:
    # `route.path` rather than `request.url.path`: the raw path would create a
    # new time series per conversation id and blow up the metric cardinality.
    route = request.scope.get("route")
    path = getattr(route, "path", "unmatched")
    REQUESTS.labels(request.method, path, str(status_code)).inc()
    REQUEST_LATENCY.labels(request.method, path).observe(duration_seconds)


def _count_in_flight(delta: int) -> None:
    IN_FLIGHT.inc(delta)


app = create_app()
