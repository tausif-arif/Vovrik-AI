"""Print the schema as SQL.

The generated output replaces `docs/06-data-model.sql`, so the documented schema
and the ORM models cannot drift. Run it after changing a model:

    uv run python -m scripts.dump_schema > ../docs/06-data-model.sql

Uses a mock connection to render the DDL, so it needs no database and no
credentials. Emission order follows the metadata, which puts tables in
dependency order, so the output can be executed top to bottom.
"""

from __future__ import annotations

import sys

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

import app.models  # noqa: F401  (importing registers every table on Base.metadata)
from app.config import Settings
from app.db.base import Base
from app.logging import configure_logging

DIALECT = postgresql.dialect()


def _definition_sql() -> list[str]:
    statements: list[str] = []
    for table in Base.metadata.sorted_tables:
        statements.append(str(CreateTable(table).compile(dialect=DIALECT)).strip() + ";")
        for index in sorted(table.indexes, key=lambda i: i.name or ""):
            statements.append(
                str(CreateIndex(index).compile(dialect=DIALECT)).strip() + ";"
            )
    return statements


HEADER = """\
-- =============================================================================
-- Canonical data model.
--
-- GENERATED FILE. Do not edit by hand.
--   source:    backend/app/models/*.py
--   regenerate: uv run python -m scripts.dump_schema > docs/06-data-model.sql
--
-- The ORM models are the source of truth. This file, and the Alembic migrations
-- generated from the same models, are both derived from them.
--
-- Schema note: tables live in the environment's own schema (DB_SCHEMA, sa_core
-- in development), not in public. Emitted here unqualified; migrations run with
-- `SET LOCAL search_path` so they resolve to that schema.
--
-- Extensions live in public so every environment can use them:
--   pgcrypto -> gen_random_uuid()   pg_trgm -> gin_trgm_ops (name/synonym search)
--
-- Row Level Security is not in this file: it is a separate migration
-- (alembic/versions/0002_row_level_security.py, the executable copy of
-- docs/07-rls.sql) because it references `app.current_tenant_id()` and is
-- applied after the tables exist.
-- =============================================================================
"""


def main() -> int:
    configure_logging(Settings(log_format="console", log_level="ERROR"))
    body = _definition_sql()
    sys.stdout.write(HEADER)
    sys.stdout.write("\n")
    sys.stdout.write("\n\n".join(body))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
