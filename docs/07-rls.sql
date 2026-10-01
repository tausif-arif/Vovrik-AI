-- =============================================================================
-- Row Level Security. Standard Postgres only (no Supabase-specific helpers).
--
-- REVIEW COPY. The executable version is
--   backend/alembic/versions/0002_row_level_security.py
-- which is generated from this logic and must be kept in step with it.
--
-- Contract with the application:
--   Every widget/admin request transaction issues, before any query:
--       SET LOCAL app.tenant_id = '<uuid>';      -- tenant scope
--       SET LOCAL app.user_id  = '<uuid>';       -- authenticated admin
--   Internal tooling (key lookup, migrations, internal admin) issues:
--       SET LOCAL app.bypass_rls = 'on';
--
-- Fail-closed by construction: with app.tenant_id unset, app.current_tenant_id()
-- is NULL, `tenant_id = NULL` is NULL, and every policy evaluates to false. A
-- forgotten SET LOCAL returns zero rows, never every row.
--
-- Note on roles: policies use `app.bypass_rls` rather than a BYPASSRLS role so
-- that no extra role setup is needed on a hosted Postgres, where the app
-- connects as the table owner. A dedicated `sa_internal` role with BYPASSRLS is
-- the stronger option and should replace this once we can create roles.
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS app;

-- The tenant for the current transaction, or NULL.
CREATE OR REPLACE FUNCTION app.current_tenant_id() RETURNS uuid
    LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid
$$;

-- The authenticated user for the current transaction, set by admin auth.
CREATE OR REPLACE FUNCTION app.current_user_id() RETURNS uuid
    LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.user_id', true), '')::uuid
$$;

CREATE OR REPLACE FUNCTION app.bypass_rls() RETURNS boolean
    LANGUAGE sql STABLE AS $$
    SELECT COALESCE(current_setting('app.bypass_rls', true), 'off') = 'on'
$$;

-- The single predicate every tenant-scoped policy uses.
CREATE OR REPLACE FUNCTION app.is_tenant(row_tenant_id uuid) RETURNS boolean
    LANGUAGE sql STABLE AS $$
    SELECT app.bypass_rls() OR row_tenant_id = app.current_tenant_id()
$$;

-- =============================================================================
-- Enable + FORCE on every table that is not platform-global.
--
-- FORCE matters: without it the table owner bypasses RLS entirely, and on a
-- hosted Postgres the app connects as the owner.
-- =============================================================================

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        -- tenant-scoped
        'tenant_domain','api_key','refresh_token','membership',
        'domain_profile','prompt_version','tag','catalog_item','catalog_item_tag',
        'knowledge_document','knowledge_chunk','vector_index_state',
        'ingestion_job','ingestion_row','conversation','message',
        'trace','tool_call','lead','lead_event','feedback',
        'usage_record','content_gap','eval_case','eval_run','eval_result','audit_log',
        -- platform tables that are still not world-readable
        'user','password_reset_request',
        -- resolved by key lookup before the tenant is known
        'tenant','vertical_pack'
    ]
    LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    END LOOP;
END;
$$;

-- tenant: readable only by itself. The gateway must read it to resolve a key,
-- and it does so with bypass in the same transaction that then sets tenant_id.
-- vertical_pack is shared platform content.
CREATE POLICY tenant_select ON tenant FOR SELECT
    USING (app.bypass_rls() OR id = app.current_tenant_id());
CREATE POLICY tenant_update ON tenant FOR UPDATE
    USING (app.bypass_rls() OR id = app.current_tenant_id())
    WITH CHECK (app.bypass_rls() OR id = app.current_tenant_id());
CREATE POLICY tenant_delete ON tenant FOR DELETE USING (app.bypass_rls());
-- Provisioning is an internal-admin action. A tenant cannot create itself, and no
-- INSERT policy would mean it cannot be created at all.
CREATE POLICY tenant_insert ON tenant FOR INSERT WITH CHECK (app.bypass_rls());

-- Every tenant may read every pack: they are shared platform content.
CREATE POLICY vertical_pack_read ON vertical_pack FOR SELECT USING (true);
-- Writes are internal-admin only. Without an INSERT policy Postgres rejects
-- every insert on the table, which would make the packs unbootstrappable.
CREATE POLICY vertical_pack_write ON vertical_pack FOR ALL
    USING (app.bypass_rls()) WITH CHECK (app.bypass_rls());

-- Password hashes and reset tokens are reachable only through bypass_rls.
CREATE POLICY user_admin_only ON "user" FOR ALL
    USING (app.bypass_rls()) WITH CHECK (app.bypass_rls());
CREATE POLICY password_reset_request_admin_only ON password_reset_request FOR ALL
    USING (app.bypass_rls()) WITH CHECK (app.bypass_rls());

-- =============================================================================
-- Uniform policies for tenant-scoped tables.
-- SELECT/UPDATE/DELETE -> app.is_tenant(tenant_id)
-- INSERT               -> the new row's tenant_id must equal the session tenant
-- =============================================================================

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'tenant_domain','api_key','domain_profile','prompt_version','tag',
        'catalog_item','catalog_item_tag','knowledge_document','knowledge_chunk',
        'vector_index_state','ingestion_job','ingestion_row','conversation','message',
        'trace','tool_call','lead','lead_event','feedback','usage_record','content_gap',
        'eval_case','eval_run','eval_result','audit_log'
    ]
    LOOP
        EXECUTE format(
            'CREATE POLICY %I ON %I FOR SELECT USING (app.is_tenant(tenant_id))', t || '_sel', t);
        EXECUTE format(
            'CREATE POLICY %I ON %I FOR INSERT WITH CHECK (app.is_tenant(tenant_id))', t || '_ins', t);
        EXECUTE format(
            'CREATE POLICY %I ON %I FOR UPDATE USING (app.is_tenant(tenant_id)) WITH CHECK (app.is_tenant(tenant_id))',
            t || '_upd', t);
        EXECUTE format(
            'CREATE POLICY %I ON %I FOR DELETE USING (app.is_tenant(tenant_id))', t || '_del', t);
    END LOOP;
END;
$$;

-- Two tables need bespoke policies.

-- refresh_token.tenant_id is nullable (internal admins have no tenant), so the
-- generic policy would lock an admin out of their own session.
CREATE POLICY refresh_token_self ON refresh_token FOR ALL
    USING (app.bypass_rls()
           OR tenant_id = app.current_tenant_id()
           OR user_id = app.current_user_id())
    WITH CHECK (app.bypass_rls() OR user_id = app.current_user_id());

-- membership: a user reads their own memberships and their tenant's members.
-- Only an internal admin writes them (the invite path), so a user cannot grant
-- themselves access to another tenant.
CREATE POLICY membership_read ON membership FOR SELECT
    USING (app.bypass_rls() OR user_id = app.current_user_id() OR tenant_id = app.current_tenant_id());
CREATE POLICY membership_write ON membership FOR ALL
    USING (app.bypass_rls()) WITH CHECK (app.bypass_rls());
