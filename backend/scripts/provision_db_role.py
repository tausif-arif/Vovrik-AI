"""Provision the runtime database role.

Why this script exists
----------------------
`FORCE ROW LEVEL SECURITY` does **not** apply to a role that has the BYPASSRLS
attribute, and it does not apply to superusers. On a hosted Postgres the `postgres`
role usually has BYPASSRLS, so an app connected as `postgres` sees every tenant's
rows no matter what the policies say. Tenant isolation then depends entirely on
the Python layer being correct, which is exactly what RLS was supposed to stop
depending on.

So the app runs as two different roles:

    DATABASE_URL         runtime, e.g. sa_app  -> NOBYPASSRLS, DML only.
                         Row Level Security is enforced here.
    DATABASE_DIRECT_URL  migrations, e.g. postgres -> owns the schema.

The runtime role is deliberately not the schema owner either: an owner bypasses
FORCE RLS as well.

Usage
-----
    uv run python -m scripts.provision_db_role --password <secret>

Run once per environment. It is idempotent, and re-running with a new password
rotates it.

To check what a connection can actually see:

    uv run python -m scripts.provision_db_role --check
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config import get_settings


def _admin_engine(url: str):
    return create_engine(url, connect_args={"sslmode": "require"})


def create_role(engine, role: str, password: str, schema: str) -> None:
    """Create the runtime role and grant it exactly what the app needs."""
    with engine.begin() as connection:
        # CREATE ROLE cannot be parameterised, and neither can a password inside a
        # DO block, so the identifiers and literal are quoted by hand. Role names
        # and passwords come from our own config, not from user input.
        safe_role = role.replace('"', '""')
        safe_password = password.replace("'", "''")

        connection.execute(
            text(
                f"""
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{safe_role}') THEN
                        CREATE ROLE "{safe_role}"
                            LOGIN
                            NOSUPERUSER
                            NOCREATEDB
                            NOCREATEROLE
                            NOINHERIT
                            NOBYPASSRLS
                            PASSWORD '{safe_password}';
                    ELSE
                        ALTER ROLE "{safe_role}"
                            NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS
                            LOGIN PASSWORD '{safe_password}';
                    END IF;
                END
                $$
                """
            )
        )
        safe_schema = schema.replace('"', '""')
        connection.execute(text(f'GRANT USAGE ON SCHEMA "{safe_schema}" TO "{safe_role}"'))
        connection.execute(
            text(
                f'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES '
                f'IN SCHEMA "{safe_schema}" TO "{safe_role}"'
            )
        )
        connection.execute(text(f'GRANT USAGE ON SCHEMA app TO "{safe_role}"'))
        connection.execute(text(f'GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA app TO "{safe_role}"'))
        # Default privileges, so a future migration's new tables are readable
        # without a manual grant step. The migration role owns them.
        connection.execute(
            text(
                f'ALTER DEFAULT PRIVILEGES IN SCHEMA "{safe_schema}" '
                f'GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO "{safe_role}"'
            )
        )


def check_enforcement(admin_url: str, schema: str, role: str, password: str) -> bool:
    """Prove RLS actually bites for this role.

    Runs the real test the policies claim to pass: seed a row as the owner, then
    connect as the runtime role with no tenant scope and confirm it cannot see
    it. Returns True when isolation holds.
    """
    probe_tenant = "rls_probe_tenant"
    probe_pack = "rls_probe_pack"

    admin = _admin_engine(admin_url)
    with admin.begin() as connection:
        connection.execute(text(f'SET search_path TO "{schema}"'))
        connection.execute(
            text(
                f"INSERT INTO vertical_pack (slug, name, definition) "
                f"VALUES ('{probe_pack}', 'probe', '{{}}') ON CONFLICT DO NOTHING"
            )
        )
        connection.execute(
            text(
                f"INSERT INTO tenant (slug, name, vertical_pack_slug) "
                f"VALUES ('{probe_tenant}', 'probe', '{probe_pack}') ON CONFLICT DO NOTHING"
            )
        )

    runtime_url = make_url(admin_url).set(username=role, password=password)
    runtime = create_engine(runtime_url, connect_args={"sslmode": "require"})
    try:
        with runtime.connect() as connection:
            connection.execute(text(f'SET search_path TO "{schema}"'))
            visible = connection.execute(text("SELECT count(*) FROM tenant")).scalar_one()
            enforced = visible == 0
    finally:
        runtime.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'SET search_path TO "{schema}"'))
            connection.execute(text(f"DELETE FROM tenant WHERE slug = '{probe_tenant}'"))
            connection.execute(text(f"DELETE FROM vertical_pack WHERE slug = '{probe_pack}'"))

    return enforced


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", default="sa_app", help="runtime role name")
    parser.add_argument("--password", help="password for the runtime role")
    parser.add_argument(
        "--check",
        action="store_true",
        help="report whether Row Level Security is enforced for the runtime role",
    )
    args = parser.parse_args(argv)

    if not args.password and not args.check:
        parser.error("--password is required unless --check is passed")

    admin_url = settings.alembic_database_url
    engine = _admin_engine(admin_url)

    if args.check:
        try:
            enforced = check_enforcement(
                admin_url, settings.db_schema, args.role, args.password or ""
            )
        except Exception as exc:
            print(f"could not connect as {args.role}: {type(exc).__name__}: {exc}")
            return 1
        print(f"Row Level Security for {args.role}: {'ENFORCED' if enforced else 'NOT ENFORCED'}")
        return 0 if enforced else 1

    create_role(engine, args.role, args.password, settings.db_schema)
    print(f"role {args.role} ready against schema {settings.db_schema}")
    print(f"set DATABASE_URL to use it, e.g. postgresql+asyncpg://{args.role}:<password>@<host>/<db>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
