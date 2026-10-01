"""Database engine and session lifecycle.

One engine per process. One session per request. The tenant GUC is set on the
session's first use by the dependency that resolved the tenant.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import Settings


def create_engine(settings: Settings) -> AsyncEngine:
    """Async engine whose connections carry the environment's search_path.

    Environment separation without separate database projects: the schema name
    comes from settings, and no model or query has to know about it.
    """
    connect_args: dict[str, object] = {}
    if settings.db_ssl:
        connect_args["ssl"] = "require"
    if not settings.db_echo:
        connect_args["command_timeout"] = settings.db_pool_timeout
    # Always, regardless of echo: a wrong search_path is a correctness bug, not
    # a debugging aid. Public stays on the path for the contrib extensions.
    connect_args["server_settings"] = {"search_path": f"{settings.db_schema},public"}

    return create_async_engine(
        settings.database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_pre_ping=True,
        pool_recycle=1800,
        echo=settings.db_echo,
        connect_args=connect_args,
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


engine: AsyncEngine | None = None
session_factory: async_sessionmaker[AsyncSession] | None = None


def init_engine(settings: Settings) -> AsyncEngine:
    """Create the process-wide engine. Called once during startup."""
    global engine, session_factory
    engine = create_engine(settings)
    session_factory = create_session_factory(engine)
    return engine


async def dispose_engine() -> None:
    global engine, session_factory
    if engine is not None:
        await engine.dispose()
    engine = None
    session_factory = None


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    if session_factory is None:  # pragma: no cover - guarded by startup
        raise RuntimeError("engine not initialised; call init_engine() first")
    return session_factory


async def session_scope() -> AsyncIterator[AsyncSession]:
    """Async context manager style session for jobs and scripts."""
    async with get_session_factory()() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
