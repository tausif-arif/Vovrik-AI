"""Expose the core tables as views in `public`.

The problem this solves: every product table lives in `sa_core`, because a dedicated
schema keeps 32 tables out of `public` where they are not part of the Supabase API
surface. But Supabase's Table Editor opens on `public`, so signing in to check whether
the app wrote anything shows an empty schema and looks like data loss when there is
none. Every row was in `sa_core` the whole time, one schema selector away.

These views put the operational tables where the dashboard already looks. They are
views, not tables: writes still go to the base table, RLS is not weakened by them
because `security_invoker` keeps the caller subject to the base table's policies, and
the base tables stay out of the Supabase REST API.

`security_invoker = true` is the load-bearing part. Without it a view runs with the
owner's rights and silently bypasses RLS, which would hand every tenant's rows to
every caller. That is exactly the bug this view would otherwise introduce.

Revocable with:
    DROP VIEW public.tenant, public.conversation, ... CASCADE;
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_admin_read_views"
down_revision = "0003_knowledge_search"

# (view name, base table) for the tables an operator actually checks day to day.
# Kept short on purpose: a view per table would be noise, and the SQL editor is
# still the escape hatch for the other two dozen.
VIEWS = [
    ("tenant", "tenant"),
    ("conversation", "conversation"),
    ("message", "message"),
    ("usage_record", "usage_record"),
    ("api_key", "api_key"),
    ("knowledge_document", "knowledge_document"),
    ("knowledge_chunk", "knowledge_chunk"),
    ("content_gap", "content_gap"),
]


# The runtime role the app connects as. Reads through the views need an explicit
# GRANT: a view is a new object and does not inherit the base table's grants, so
# without this the app gets "permission denied for view tenant" on tables it can
# already read in sa_core.
RUNTIME_ROLE = "sa_app"


def upgrade() -> None:
    for view_name, base_table in VIEWS:
        op.execute(
            f"CREATE OR REPLACE VIEW public.{view_name} "
            f"WITH (security_invoker = true) AS SELECT * FROM sa_core.{base_table}"
        )
        # SELECT only. These are read windows onto the data, not a second write path:
        # writes go through the app so validation and RLS policy stay in one place.
        op.execute(f"GRANT SELECT ON public.{view_name} TO {RUNTIME_ROLE}")


def downgrade() -> None:
    for view_name, _ in reversed(VIEWS):
        op.execute(f"DROP VIEW IF EXISTS public.{view_name} CASCADE")


_ = sa
