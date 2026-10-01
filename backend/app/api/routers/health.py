"""Health and metrics.

Two different questions, deliberately separate:

- `/health/live` — is the process running? No dependencies touched. It must not
  check the database, because a database blip should not make the orchestrator
  restart otherwise-healthy pods and make the outage worse.
- `/health/ready` — can this process actually serve a request? Checks the
  database, whether Row Level Security is genuinely enforced for the connected
  role, the KV backend, the LLM provider and tracing.

`/health/ready` reports `kv: "redis" | "memory"`. That is how "no Redis in
development" stays honest: a memory KV store is a valid, working single-worker
setup, but it should never be invisible.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import text

from app.integrations.metrics import render as render_metrics

router = APIRouter(tags=["ops"])


@router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


async def _check_db(request: Request) -> tuple[bool, str]:
    from app.db.session import get_session_factory

    try:
        async with get_session_factory()() as session:
            await session.execute(text("SELECT 1"))
        return True, "ok"
    except Exception as exc:
        return False, type(exc).__name__


async def _check_kv(request: Request) -> tuple[bool, str]:
    state = request.app.state
    try:
        kv = getattr(state, "kv", None)
        if kv is None:
            return False, "kv not initialised"
        await kv.set("health:probe", "1", ttl_seconds=10)
        value = await kv.get("health:probe")
        ok = value == "1"
        return ok, kv.backend if ok else "write/read mismatch"
    except Exception as exc:
        return False, f"{type(exc).__name__}"


async def _check_rls(request: Request) -> tuple[bool, str]:
    """Report whether Row Level Security can actually bite for this connection.

    This is the check people skip, and skipping it is how a whole platform ships
    with tenant isolation that is purely decorative. `FORCE ROW LEVEL SECURITY`
    does not apply to a superuser or to a role holding BYPASSRLS, and the
    `postgres` role on a hosted Postgres usually holds it. A process connected as
    such a role reads every tenant's rows no matter what the policies say.

    So we ask the database directly which role we are and whether it bypasses
    RLS, rather than trusting the DDL we wrote.
    """
    from app.db.session import get_session_factory

    try:
        async with get_session_factory()() as session:
            row = (
                await session.execute(
                    text(
                        "SELECT current_user, rolsuper, rolbypassrls "
                        "FROM pg_roles WHERE rolname = current_user"
                    )
                )
            ).one()
        role, is_superuser, bypasses = row
        if is_superuser or bypasses:
            return False, (
                f"{role} bypasses RLS; run scripts/provision_db_role.py and point "
                "DATABASE_URL at that role"
            )
        return True, role
    except Exception as exc:
        return False, type(exc).__name__


async def _check_llm(request: Request) -> tuple[bool, str]:
    """Reports configuration, not reachability.

    A live call to the provider on every readiness probe would burn quota and
    make our own health depend on someone else's uptime. P0 checks that the key
    is present and the model is named; real provider health shows up in the
    metrics as request failures.
    """
    state = request.app.state
    settings = state.settings
    provider = settings.llm_provider
    key = {
        "groq": settings.groq_api_key,
        "openai": settings.openai_api_key,
        "gemini": settings.google_api_key,
    }[provider]
    if not key:
        return False, f"no API key for {provider}"
    model = settings.llm_fast_model
    return True, f"{provider}:{model}"


def _check_tracing(request: Request) -> tuple[bool, str]:
    tracer = getattr(request.app.state, "tracer", None)
    backend = tracer.backend if tracer else "noop"
    return True, backend


@router.get("/health/ready")
async def ready(request: Request, response: Response) -> dict[str, Any]:
    db_ok, db_detail = await _check_db(request)
    rls_ok, rls_detail = await _check_rls(request)
    kv_ok, kv_detail = await _check_kv(request)
    llm_ok, llm_detail = await _check_llm(request)
    trace_ok, trace_detail = _check_tracing(request)

    checks = {
        "db": {"ok": db_ok, "detail": db_detail},
        "rls": {"ok": rls_ok, "detail": rls_detail},
        "kv": {"ok": kv_ok, "detail": kv_detail},
        "llm": {"ok": llm_ok, "detail": llm_detail},
        "tracing": {"ok": trace_ok, "detail": trace_detail},
    }
    all_ok = all(check["ok"] for check in checks.values())

    # 503 when a dependency is unusable, so a load balancer removes this pod.
    # The body is identical either way, so callers can still read the detail.
    if not all_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {"status": "ready" if all_ok else "degraded", "checks": checks}


@router.get("/metrics", include_in_schema=False)
async def metrics() -> Response:
    """Prometheus scrape endpoint.

    Excluded from the schema on purpose: it is for machines, not for the people
    reading `/docs`. Served without auth because a scraper cannot present a tenant
    token; it exposes only counters and latencies, never tenant identifiers.
    """
    body, content_type = render_metrics()
    return Response(content=body, media_type=content_type)
