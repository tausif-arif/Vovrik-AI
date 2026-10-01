"""Alembic environment.

Two things this file does that are worth knowing:

1. It reads the database URL from settings, so credentials live in one place.
2. It puts `DB_SCHEMA` in the connection's `search_path` and stores
   `alembic_version` in that schema too. That is how dev, staging and production
   share one Postgres database without any model or query knowing the schema
   name.

DDL and RLS policies are, of course, SQL. Everything that reads or writes rows
at runtime goes through the ORM.
"""

from __future__ import annotations

from logging.config import fileConfig

from sqlalchemy import create_engine, text

import app.models  # noqa: F401 - registers every table on Base.metadata
from alembic import context
from app.config import get_settings
from app.db.base import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
schema = settings.db_schema

target_metadata = Base.metadata


def _include_schemas() -> dict[str, str | bool]:
    # Autogenerate must see exactly one schema: ours. Supabase ships tables in
    # auth, storage and realtime, and without this we would "detect" and try to
    # drop them.
    return {"version_table_schema": schema, "include_schemas": False}


def run_migrations_offline() -> None:
    context.configure(
        url=settings.alembic_database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        **_include_schemas(),
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connect_args: dict[str, object] = {}
    if settings.db_ssl:
        # psycopg takes libpq's `sslmode`; asyncpg takes `ssl`. Different names,
        # same intent, so each place uses the one its driver understands.
        connect_args["sslmode"] = "require"

    engine = create_engine(
        settings.alembic_database_url,
        poolclass=None,
        connect_args=connect_args,
    )
    with engine.connect() as connection:
        # The schema has to exist before Alembic can create alembic_version in it.
        connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
        connection.commit()
        # Only our schema on the path, so autogenerate never sees vendor tables.
        connection.execute(text(f'SET search_path TO "{schema}"'))
        connection.commit()

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            **_include_schemas(),
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
