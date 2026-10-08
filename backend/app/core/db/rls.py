"""Row-Level Security (RLS) Tenant Context Management.

Architecture & Security Isolation:
-----------------------------------
1. The Problem:
   - In a multi-tenant platform, a bug in an application WHERE clause could inadvertently leak
     one client's data (products, documents, chats, leads) to another client.
2. The Database-Enforced Solution:
   - PostgreSQL Row Level Security (RLS) is enabled and FORCED on all tenant tables.
   - The application sets transaction-scoped session settings (GUCs):
       `SELECT set_config('app.tenant_id', '<uuid>', true)`
   - PostgreSQL policies automatically filter every SELECT, UPDATE, DELETE to the active tenant ID,
     regardless of whether the application developer remembered to write `WHERE tenant_id = ...`.
3. Strict Lifecycle:
   - When a connection finishes its request, `clear_tenant()` is executed before returning the
     connection to the connection pool. This guarantees the next borrower never inherits an
     old tenant's context.
4. Internal Admin Bypass:
   - `set_bypass_rls()` is ONLY used in authenticated internal admin or system migration paths.
   - It is immediately cleared with `clear_bypass_rls()` after the operation completes.
"""

from __future__ import annotations

from app.db.rls import (
    BYPASS_SETTING,
    TENANT_SETTING,
    USER_SETTING,
    clear_bypass_rls,
    clear_tenant,
    set_bypass_rls,
    set_tenant,
    set_user,
)

__all__ = [
    "BYPASS_SETTING",
    "TENANT_SETTING",
    "USER_SETTING",
    "clear_bypass_rls",
    "clear_tenant",
    "set_bypass_rls",
    "set_tenant",
    "set_user",
]
