"""Database Engine Lifecycle & Async Session Management.

Architecture & Best Practices:
-------------------------------
1. Single Engine Per Process:
   - Initialized at application startup in `lifespan()` via `init_engine(settings)`.
   - Disposed gracefully on shutdown via `dispose_engine()` to release open connections.
2. Connection Pooling & Security:
   - SSL is enforced (`ssl='require'`) for secure communication with hosted PostgreSQL (Supabase).
   - `search_path` is explicitly configured to `{settings.db_schema},public` to ensure query isolation
     without hardcoding schema prefixes into models or queries.
   - `pool_pre_ping=True` and `pool_recycle=1800` prevent stale connections across restarts or firewalls.
3. Session Scoping:
   - One session per HTTP request (via FastAPI dependencies).
   - Sessions are transactional: commit on success, rollback on error, and clear tenant context before
     returning the connection to the pool.
"""

from __future__ import annotations

from app.db.session import (
    create_engine,
    create_session_factory,
    dispose_engine,
    get_session_factory,
    init_engine,
    session_scope,
)

__all__ = [
    "create_engine",
    "create_session_factory",
    "dispose_engine",
    "get_session_factory",
    "init_engine",
    "session_scope",
]
