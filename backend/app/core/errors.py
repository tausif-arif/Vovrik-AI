"""Standard Application Error Taxonomy (RFC 7807 Problem Details).

Architecture & API Contract:
-----------------------------
1. Unified Error Contract:
   - All expected runtime errors inherit from `AppError`.
   - Never return ad-hoc error shapes or bare 500 strings to clients.
   - Outputs RFC 7807 JSON with `code` (stable machine-readable error identifier),
     `title` (human summary), `detail` (specific context), and `trace_id` (request ID).
2. Status Code Guarantees:
   - 400 ValidationFailed: Invalid parameters or user input.
   - 401 Unauthorized / BadCredentials / SessionExpired: Authentication failures.
   - 403 Forbidden / OriginNotAllowed: Authenticated, but lacking permission.
   - 404 NotFound: Missing resource.
   - 409 Conflict: Unique constraint violation (e.g. duplicate slug).
   - 429 RateLimited: Throttled by rate limiter (returns Retry-After header).
   - 503 ProviderUnavailable / DataStoreUnavailable: Upstream service failure.
"""

from __future__ import annotations

from app.errors import (
    AccountLocked,
    AppError,
    BadCredentials,
    BudgetExceeded,
    Conflict,
    DataStoreUnavailable,
    Forbidden,
    InvalidApiKey,
    KillSwitchOn,
    NotFound,
    OriginNotAllowed,
    ProviderUnavailable,
    RateLimited,
    SessionExpired,
    TenantPaused,
    TenantSelectionRequired,
    Unauthorized,
    ValidationFailed,
    problem_response,
)

__all__ = [
    "AccountLocked",
    "AppError",
    "BadCredentials",
    "BudgetExceeded",
    "Conflict",
    "DataStoreUnavailable",
    "Forbidden",
    "InvalidApiKey",
    "KillSwitchOn",
    "NotFound",
    "OriginNotAllowed",
    "ProviderUnavailable",
    "RateLimited",
    "SessionExpired",
    "TenantPaused",
    "TenantSelectionRequired",
    "Unauthorized",
    "ValidationFailed",
    "problem_response",
]
