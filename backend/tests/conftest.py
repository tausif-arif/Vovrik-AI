"""Shared test fixtures.

Two rules the suite follows:

1. Unit tests never touch a database. Anything that needs Postgres is marked
   `integration` and skipped unless `--run-db` is passed, so `pytest` is fast
   and works on a machine with no database at all.
2. Tests construct `Settings` explicitly instead of reading `.env`, so a
   developer's local values can never change a test result.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Engine as SyncEngine
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.base import Base
from app.db.session import dispose_engine, init_engine
from app.integrations.kv import MemoryKvStore
from app.models.tenant import Tenant

# The tenant factory is a closure, so it cannot be spelled as a plain type. Naming it
# is what makes the fixture signature readable instead of `"Callable[..., Awaitable]"`
# in every test that wants to know what `make_tenant` returns.
MakeTenant = Callable[..., Awaitable["Tenant"]]


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-db",
        action="store_true",
        default=False,
        help="run integration tests that need a real Postgres",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--run-db"):
        return
    skip = pytest.mark.skip(reason="needs a database; pass --run-db")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def settings() -> Settings:
    """Deterministic settings. No .env, no network, no secrets from disk."""
    return Settings(
        app_env="development",
        log_format="console",
        log_level="WARNING",
        database_url="postgresql+asyncpg://u:p@localhost:5432/sa_test",
        database_direct_url="postgresql+psycopg://u:p@localhost:5432/sa_test",
        db_schema="sa_test",
        db_pool_size=2,
        db_max_overflow=0,
        db_ssl=False,
        jwt_secret="x" * 48,
        api_key_hash_pepper="p" * 48,
        visitor_hash_salt="s" * 48,
        session_token_ttl_seconds=1800,
    )


@pytest.fixture
def kv() -> MemoryKvStore:
    return MemoryKvStore()


@pytest.fixture
def tenant_id() -> uuid.UUID:
    return uuid.uuid4()


TEST_SCHEMA = "sa_pytest"


@pytest.fixture(scope="session")
def db_settings() -> Settings:
    """Real credentials from the environment, pointed at a disposable schema.

    Two deliberate differences from development:

    - The schema is forced, because teardown drops whatever it created. Reading
      `DB_SCHEMA` from `.env` would let a test run take out a dev database.
    - The runtime role is the same NOBYPASSRLS role the app uses, so RLS is
      enforced while the tests run. Connecting the suite as `postgres` would make
      every tenancy test pass vacuously.
    """
    from app.config import Settings as EnvSettings

    base = EnvSettings(_env_file=None)
    return base.model_copy(update={"db_schema": TEST_SCHEMA})


@pytest.fixture(scope="session")
def admin_url() -> str:
    """Privileged URL, used only to create and drop the test schema.

    This is the owner connection. Tests never query through it, because the whole
    point of the runtime role is that queries go somewhere RLS applies.
    """
    from app.config import Settings as EnvSettings

    return EnvSettings(_env_file=None).alembic_database_url


def _admin_engine(url: str) -> SyncEngine:
    """Privileged sync engine, for schema creation and migration runs only."""
    return create_engine(url, connect_args={"sslmode": "require"})


def _grant_to_runtime_role(admin_url: str, runtime_url: str, schema: str) -> None:
    """Let the runtime role use a freshly created test schema.

    Migrations run as the owner, so the new tables are owned by a role the tests
    do not connect as. Without this the tests would fail on permissions rather
    than on behaviour, which is a much harder failure to read.
    """
    role = make_url(runtime_url).username
    engine = _admin_engine(admin_url)
    with engine.begin() as connection:
        connection.execute(text(f'GRANT USAGE ON SCHEMA "{schema}" TO "{role}"'))
        connection.execute(
            text(
                f'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES '
                f'IN SCHEMA "{schema}" TO "{role}"'
            )
        )
        # Sequences only take USAGE/SELECT; the DML privileges do not apply.
        connection.execute(
            text(f'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA "{schema}" TO "{role}"')
        )
        connection.execute(text(f'GRANT USAGE ON SCHEMA app TO "{role}"'))
        connection.execute(text(f'GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA app TO "{role}"'))
    engine.dispose()


@pytest.fixture
async def make_tenant(db_session: AsyncSession) -> AsyncIterator[MakeTenant]:
    """Factory for a tenant plus its domain allowlist.

    Most integration tests need a real tenant because almost every table has a
    foreign key to one, and hand-writing that setup in each test file invites
    them to drift apart.
    """
    import app.models  # noqa: F401
    from app.db.rls import set_bypass_rls
    from app.models.config_tables import VerticalPack
    from app.models.tenant import Tenant, TenantDomain

    # Seeding needs platform-wide write access: `vertical_pack` and `tenant` are
    # internal-admin content, never written by a tenant request. This is the same
    # path the admin API uses.
    await set_bypass_rls(db_session)

    existing_pack = (
        await db_session.execute(
            select(VerticalPack).where(VerticalPack.slug == "sales")
        )
    ).scalar_one_or_none()
    if existing_pack is None:
        db_session.add(
            VerticalPack(
                slug="sales",
                name="Sales",
                definition={
                    "name": "Sales",
                    "greeting": "Hi! How can I help you today?",
                    "chips": [],
                },
            )
        )
        await db_session.flush()

    async def _make(
        *,
        slug: str = "acme",
        name: str = "Acme",
        status: str = "active",
        kill_switch: bool = False,
        origins: list[str] | None = None,
        settings_json: dict | None = None,
    ) -> Tenant:
        tenant = Tenant(
            slug=slug,
            name=name,
            vertical_pack_slug="sales",
            status=status,
            kill_switch=kill_switch,
            settings=settings_json or {},
        )
        db_session.add(tenant)
        await db_session.flush()
        for origin in origins or []:
            db_session.add(
                TenantDomain(tenant_id=tenant.id, origin=origin, is_widget_origin=True)
            )
        await db_session.flush()
        return tenant

    yield _make
    await db_session.rollback()


@pytest.fixture(scope="session")
def migrated_schema(db_settings: Settings, admin_url: str) -> Iterator[str]:
    """Build the test schema by running the real Alembic migrations.

    `Base.metadata.create_all()` would be quicker but it would not apply the RLS
    migration, so the tenancy tests would run against a database with no policies
    and pass for the wrong reason. Running the migrations means the tests
    exercise what production actually gets, including that `upgrade head` works
    from an empty database.

    Session-scoped: migrations once, then each test rolls back its own work.
    """
    from alembic.config import Config

    from alembic import command
    from app.config import get_settings

    sync_engine = _admin_engine(admin_url)
    with sync_engine.begin() as connection:
        connection.execute(
            text(f'DROP SCHEMA IF EXISTS "{db_settings.db_schema}" CASCADE')
        )
    sync_engine.dispose()

    backend_root = Path(__file__).resolve().parent.parent
    config = Config(str(backend_root / "alembic.ini"))
    # env.py builds the URL from settings, so nothing is set here. Passing it via
    # set_main_option would also break: configparser treats the `%` in a
    # percent-encoded password as interpolation syntax.
    config.set_main_option("script_location", str(backend_root / "alembic"))
    # env.py reads the schema from settings, so point the process env at the
    # test schema for the duration of the migration run.
    # env.py reads its target through `get_settings()`, which is lru_cached. If
    # any earlier test populated that cache, the migration would run against the
    # schema from `.env` instead of the test schema, and pass vacuously. Clear it,
    # point the environment at the test schema and the owner connection, then
    # clear it again so the cache cannot leak the test schema either.
    saved_env = {
        key: os.environ.get(key)
        for key in ("DB_SCHEMA", "DATABASE_URL", "DATABASE_DIRECT_URL")
    }
    os.environ["DB_SCHEMA"] = db_settings.db_schema
    os.environ["DATABASE_URL"] = db_settings.database_url
    os.environ["DATABASE_DIRECT_URL"] = admin_url
    get_settings.cache_clear()
    try:
        command.upgrade(config, "head")
    finally:
        for key, value in saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        get_settings.cache_clear()

    _grant_to_runtime_role(admin_url, db_settings.database_url, db_settings.db_schema)

    yield db_settings.db_schema

    sync_engine = _admin_engine(admin_url)
    with sync_engine.begin() as connection:
        connection.execute(
            text(f'DROP SCHEMA IF EXISTS "{db_settings.db_schema}" CASCADE')
        )
    sync_engine.dispose()


@pytest.fixture
async def db_session(
    db_settings: Settings, migrated_schema: str, admin_url: str
) -> AsyncIterator[AsyncSession]:
    """A session against the migrated test schema. Requires --run-db.

    Tests commit for real here, on purpose. Several RLS tests are about
    transaction boundaries: they set a scope, commit, and assert the scope is
    gone. A savepoint wrapper would make `commit()` mean "release the savepoint"
    and quietly stop testing the thing being tested, so isolation comes from
    truncating between tests instead.
    """
    init_engine(db_settings)
    from app.db.session import get_session_factory

    try:
        async with get_session_factory()() as session:
            yield session
    finally:
        await dispose_engine()
        _truncate(db_settings, admin_url)


def _truncate(db_settings: Settings, admin_url: str) -> None:
    """Empty every table so tests cannot see each other's rows.

    Done with the owner connection because TRUNCATE needs table ownership, and
    `CASCADE` because the tables reference each other. Doing this per test beats
    rebuilding the schema per test: migration runs once, so the suite stays fast.
    """
    import app.models  # noqa: F401

    tables = ", ".join(f'"{table.name}"' for table in Base.metadata.tables.values())
    if not tables:
        return

    engine = _admin_engine(admin_url)
    try:
        with engine.begin() as connection:
            connection.execute(text(f'SET search_path TO "{db_settings.db_schema}"'))
            connection.execute(text(f'TRUNCATE {tables} RESTART IDENTITY CASCADE'))
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def event_loop() -> Iterator[asyncio.AbstractEventLoop]:
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()
