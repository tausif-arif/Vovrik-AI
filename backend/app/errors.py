"""Error taxonomy.

One place that decides which HTTP status an error becomes, so a router never
has to think about it. Codes are stable strings: the frontend switches on
`code`, humans read `detail`.
"""

from __future__ import annotations

from typing import Any

from fastapi import status
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base class for every error we raise deliberately."""

    code: str = "internal_error"
    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    title: str = "Something went wrong"

    def __init__(
        self,
        detail: str | None = None,
        *,
        code: str | None = None,
        status_code: int | None = None,
        extra: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.detail = detail or self.title
        self.code = code or self.code
        self.status_code = status_code or self.status_code
        self.extra = extra or {}
        # For the responses where the protocol has something to say about when to
        # come back: Retry-After on 429, Location on a redirect. A 429 without it
        # leaves the client guessing, and guessing means an immediate retry.
        self.headers = headers or {}
        super().__init__(self.detail)

    def to_problem(self, request_id: str, *, type_base_url: str = "") -> dict[str, Any]:
        # RFC 7807 requires `type` to be a URI. When we have no documentation to point
        # at, "about:blank" is the spec's own answer for "no URI available" -- it is
        # valid, honest, and renders as nothing in a browser. Inventing a domain here
        # would put a dead link in front of every API consumer.
        problem_type = (
            f"{type_base_url.rstrip('/')}/{self.code}" if type_base_url else "about:blank"
        )
        return {
            "type": problem_type,
            "title": self.title,
            "status": self.status_code,
            "detail": self.detail,
            "code": self.code,
            "trace_id": request_id,
            **({"errors": self.extra} if self.extra else {}),
        }


# --- gateway / widget -------------------------------------------------------


class InvalidApiKey(AppError):
    code = "invalid_key"
    status_code = status.HTTP_401_UNAUTHORIZED
    title = "Invalid widget key"


class OriginNotAllowed(AppError):
    code = "origin_not_allowed"
    status_code = status.HTTP_403_FORBIDDEN
    title = "Origin not allowed"


class SessionExpired(AppError):
    code = "session_expired"
    status_code = status.HTTP_401_UNAUTHORIZED
    title = "Session expired"


class TenantPaused(AppError):
    code = "tenant_archived"
    status_code = status.HTTP_410_GONE
    title = "Tenant is archived"


class KillSwitchOn(AppError):
    code = "kill_switch_on"
    status_code = status.HTTP_423_LOCKED
    title = "Assistant temporarily unavailable"


class RateLimited(AppError):
    code = "rate_limited"
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    title = "Too many requests"


class BudgetExceeded(AppError):
    code = "budget_exceeded"
    status_code = status.HTTP_402_PAYMENT_REQUIRED
    title = "Usage limit reached"


# --- admin auth -------------------------------------------------------------


class Unauthorized(AppError):
    code = "unauthorized"
    status_code = status.HTTP_401_UNAUTHORIZED
    title = "Authentication required"


class Forbidden(AppError):
    code = "forbidden"
    status_code = status.HTTP_403_FORBIDDEN
    title = "Not allowed"


class BadCredentials(AppError):
    code = "bad_credentials"
    status_code = status.HTTP_401_UNAUTHORIZED
    title = "Incorrect email or password"


class AccountLocked(AppError):
    code = "account_locked"
    status_code = status.HTTP_423_LOCKED
    title = "Account temporarily locked"


class TenantSelectionRequired(AppError):
    """A user with more than one tenant must pick which workspace to open.

    Distinct from `Unauthorized` on purpose: the credentials were correct, so this
    is not an auth failure and must not read as one. The allowed tenant ids travel in
    `extra` so the client can render a picker without a second round trip.
    """

    code = "tenant_selection_required"
    status_code = status.HTTP_409_CONFLICT
    title = "Choose a workspace"

    def __init__(self, tenant_ids: list[str]) -> None:
        super().__init__(
            "this account has access to more than one workspace",
            extra={"tenant_ids": tenant_ids},
        )


# --- generic ----------------------------------------------------------------


class NotFound(AppError):
    code = "not_found"
    status_code = status.HTTP_404_NOT_FOUND
    title = "Not found"


class ValidationFailed(AppError):
    code = "validation_failed"
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    title = "Validation failed"


class Conflict(AppError):
    code = "conflict"
    status_code = status.HTTP_409_CONFLICT
    title = "Conflict"


class ProviderUnavailable(AppError):
    """An LLM or data provider is down. Usually degraded into a fallback."""

    code = "provider_unavailable"
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    title = "Upstream provider unavailable"


class DataStoreUnavailable(AppError):
    code = "database_unavailable"
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    title = "Database unavailable"


def problem_response(
    error: AppError, request_id: str, *, type_base_url: str = ""
) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code,
        content=error.to_problem(request_id, type_base_url=type_base_url),
        media_type="application/problem+json",
        headers=error.headers or None,
    )
