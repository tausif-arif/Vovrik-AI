"""Middleware.

Three pieces, each doing one thing:

- `RequestIdMiddleware` assigns or adopts an `X-Request-Id` and puts it in the
  log context. Adopted rather than always generated, so a request that crosses a
  proxy keeps one id end to end.
- `AccessLogMiddleware` emits one structured line per request. Deliberately not
  logging bodies or auth headers: this is a shared log sink and those fields do
  not belong in it.
- The CORS configuration lives in `main.py` because FastAPI's own CORSMiddleware
  is better than anything hand-rolled, and its behaviour around preflight is
  easy to get subtly wrong.
"""

from __future__ import annotations

import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

REQUEST_ID_HEADER = "X-Request-Id"


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Give every request an id, and echo it back."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER)
        request_id = incoming if incoming and len(incoming) <= 128 else uuid.uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = request_id
        return response


class AccessLogMiddleware(BaseHTTPMiddleware):
    """One structured line per request: id, method, path, status, duration."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        started = time.perf_counter()
        request_id = getattr(request.state, "request_id", "-")

        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            _log(
                "request_failed",
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                duration_ms=duration_ms,
            )
            raise

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        _log(
            "request",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=duration_ms,
        )
        return response


def _log(event: str, **fields: object) -> None:
    from app.logging import get_logger

    logger = get_logger("app.api")
    level = "error" if event == "request_failed" else "info"
    getattr(logger, level)(event, **fields)
