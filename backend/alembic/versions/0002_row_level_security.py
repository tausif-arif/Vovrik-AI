"""Row Level Security.

Executable copy of docs/07-rls.sql. That file is the review copy; this one is
what runs. Keep them in step: if you change a policy, change it in both.

Contract with the application, set as the first statement of every request
transaction (see app/db/rls.py):

    SET LOCAL app.tenant_id = '<uuid>'
    SET LOCAL app.user_id  = '<uuid>'   -- authenticated admin, a few policies
    SET LOCAL app.bypass_rls = 'on'     -- internal-admin paths only

Fail-closed by construction: with app.tenant_id unset, app.current_tenant_id()
is NULL, `tenant_id = NULL` is NULL, and every policy evaluates to false. A
forgotten SET LOCAL returns zero rows, never every row.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from app.config import get_settings

revision: str = "0002_row_level_security"
down_revision: str | None = "30beb478e622"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

schema = get_settings().db_schema

# Every table that carries a tenant_id and must never be readable across tenants.
TENANT_TABLES = [
    "tenant_domain", "api_key", "refresh_token", "membership",
    "domain_profile", "prompt_version", "tag", "catalog_item", "catalog_item_tag",
    "knowledge_document", "knowledge_chunk", "vector_index_state",
    "ingestion_job", "ingestion_row", "conversation", "message",
    "trace", "tool_call", "lead", "lead_event", "feedback",
    "usage_record", "content_gap", "eval_case", "eval_run", "eval_result", "audit_log",
]

# Same list, minus the two that need bespoke policies.
UNIFORM_TABLES = [t for t in TENANT_TABLES if t not in ("refresh_token", "membership")]

# Tables that are not tenant-scoped but still must not be world-readable.
# `user` holds password hashes, so it is reachable only through bypass_rls.
PLATFORM_TABLES = ["user", "password_reset_request"]

ALL_TABLES = [*TENANT_TABLES, *PLATFORM_TABLES, "tenant", "vertical_pack"]


def upgrade() -> None:
    # Unqualified table names below resolve to our schema only, never to the
    # vendor schemas that ship with a hosted Postgres.
    op.execute(f'SET LOCAL search_path TO "{schema}"')

    op.execute("""
        CREATE SCHEMA IF NOT EXISTS app
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION app.current_tenant_id() RETURNS uuid
            LANGUAGE sql STABLE AS $$
            SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid
        $$
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION app.current_user_id() RETURNS uuid
            LANGUAGE sql STABLE AS $$
            SELECT NULLIF(current_setting('app.user_id', true), '')::uuid
        $$
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION app.bypass_rls() RETURNS boolean
            LANGUAGE sql STABLE AS $$
            SELECT COALESCE(current_setting('app.bypass_rls', true), 'off') = 'on'
        $$
    """)

    # The single predicate every tenant-scoped policy uses.
    op.execute("""
        CREATE OR REPLACE FUNCTION app.is_tenant(row_tenant_id uuid) RETURNS boolean
            LANGUAGE sql STABLE AS $$
            SELECT app.bypass_rls() OR row_tenant_id = app.current_tenant_id()
        $$
    """)

    # ENABLE + FORCE. FORCE matters: without it the table owner (our `postgres`
    # role on a hosted Postgres) would bypass RLS entirely.
    for table in ALL_TABLES:
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')

    # tenant is readable only by itself (the gateway resolves a key to one
    # tenant). vertical_pack is platform content.
    op.execute("""
        CREATE POLICY tenant_select ON tenant FOR SELECT
            USING (app.bypass_rls() OR id = app.current_tenant_id())
    """)
    op.execute("""
        CREATE POLICY tenant_update ON tenant FOR UPDATE
            USING (app.bypass_rls() OR id = app.current_tenant_id())
            WITH CHECK (app.bypass_rls() OR id = app.current_tenant_id())
    """)
    op.execute("CREATE POLICY tenant_delete ON tenant FOR DELETE USING (app.bypass_rls())")
    # Provisioning is an internal-admin action. A tenant cannot create itself, and
    # no INSERT policy would mean it cannot be created at all.
    op.execute(
        "CREATE POLICY tenant_insert ON tenant FOR INSERT "
        "WITH CHECK (app.bypass_rls())"
    )
    # Every tenant may read every pack: they are shared platform content.
    op.execute("CREATE POLICY vertical_pack_read ON vertical_pack FOR SELECT USING (true)")
    # Writes are internal-admin only. Without these policies an INSERT would be
    # denied outright (a table with no INSERT policy rejects every insert), which
    # is correct for a tenant but makes the pack table unbootstrappable.
    op.execute(
        "CREATE POLICY vertical_pack_write ON vertical_pack FOR ALL "
        "USING (app.bypass_rls()) WITH CHECK (app.bypass_rls())"
    )

    # Password hashes and reset tokens: internal admins only.
    op.execute("""
        CREATE POLICY user_admin_only ON "user" FOR ALL
            USING (app.bypass_rls()) WITH CHECK (app.bypass_rls())
    """)
    op.execute("""
        CREATE POLICY password_reset_request_admin_only ON password_reset_request FOR ALL
            USING (app.bypass_rls()) WITH CHECK (app.bypass_rls())
    """)

    for table in UNIFORM_TABLES:
        op.execute(
            f"CREATE POLICY {table}_sel ON {table} FOR SELECT "
            "USING (app.is_tenant(tenant_id))"
        )
        op.execute(
            f"CREATE POLICY {table}_ins ON {table} FOR INSERT "
            "WITH CHECK (app.is_tenant(tenant_id))"
        )
        op.execute(
            f"CREATE POLICY {table}_upd ON {table} FOR UPDATE "
            "USING (app.is_tenant(tenant_id)) WITH CHECK (app.is_tenant(tenant_id))"
        )
        op.execute(
            f"CREATE POLICY {table}_del ON {table} FOR DELETE "
            "USING (app.is_tenant(tenant_id))"
        )

    # refresh_token.tenant_id is nullable (internal admins have no tenant), so
    # the uniform policy would lock an admin out of their own session.
    op.execute("""
        CREATE POLICY refresh_token_self ON refresh_token FOR ALL
            USING (app.bypass_rls()
                   OR tenant_id = app.current_tenant_id()
                   OR user_id = app.current_user_id())
            WITH CHECK (app.bypass_rls() OR user_id = app.current_user_id())
    """)

    # A user reads their own memberships and their tenant's members. Only an
    # internal admin writes them (the invite path), so a user cannot grant
    # themselves access to another tenant.
    op.execute("""
        CREATE POLICY membership_read ON membership FOR SELECT
            USING (app.bypass_rls()
                   OR user_id = app.current_user_id()
                   OR tenant_id = app.current_tenant_id())
    """)
    op.execute("""
        CREATE POLICY membership_write ON membership FOR ALL
            USING (app.bypass_rls()) WITH CHECK (app.bypass_rls())
    """)


def downgrade() -> None:
    op.execute(f'SET LOCAL search_path TO "{schema}"')

    for table in TENANT_TABLES:
        for suffix in ("sel", "ins", "upd", "del"):
            op.execute(f"DROP POLICY IF EXISTS {table}_{suffix} ON {table}")
    op.execute("DROP POLICY IF EXISTS refresh_token_self ON refresh_token")
    op.execute("DROP POLICY IF EXISTS membership_read ON membership")
    op.execute("DROP POLICY IF EXISTS membership_write ON membership")
    op.execute('DROP POLICY IF EXISTS user_admin_only ON "user"')
    op.execute("DROP POLICY IF EXISTS password_reset_request_admin_only ON password_reset_request")
    op.execute("DROP POLICY IF EXISTS vertical_pack_write ON vertical_pack")
    op.execute("DROP POLICY IF EXISTS vertical_pack_read ON vertical_pack")
    op.execute("DROP POLICY IF EXISTS tenant_select ON tenant")
    op.execute("DROP POLICY IF EXISTS tenant_update ON tenant")
    op.execute("DROP POLICY IF EXISTS tenant_insert ON tenant")
    op.execute("DROP POLICY IF EXISTS tenant_delete ON tenant")

    for table in ALL_TABLES:
        op.execute(f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')

    op.execute("DROP FUNCTION IF EXISTS app.is_tenant(uuid)")
    op.execute("DROP FUNCTION IF EXISTS app.bypass_rls()")
    op.execute("DROP FUNCTION IF EXISTS app.current_user_id()")
    op.execute("DROP FUNCTION IF EXISTS app.current_tenant_id()")
    # The `app` schema is left in place: it is a namespace, not data.
