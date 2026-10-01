# Data model notes, index justification, portability

The canonical DDL is `06-data-model.sql`, the security layer is `07-rls.sql`. This file explains *why*.

## 6.1 Tables, grouped

31 tables. No table per industry, per the brief.

| Group | Tables |
|---|---|
| Identity and access | `tenant`, `tenant_domain`, `api_key`, `user`, `membership`, `password_reset_request`, `refresh_token` |
| Versioned prompt/config | `vertical_pack`, `domain_profile`, `prompt_version`, `vector_index_state` |
| Content | `tag`, `catalog_item`, `catalog_item_tag`, `knowledge_document`, `knowledge_chunk` |
| Ingestion | `ingestion_job`, `ingestion_row` |
| Conversation | `conversation`, `message` |
| Observability | `trace`, `tool_call`, `usage_record`, `content_gap`, `audit_log` |
| Outcomes | `lead`, `lead_event`, `feedback` |
| Evals | `eval_case`, `eval_run`, `eval_result` |

`password_reset_request` holds requested password resets. No mail provider is
configured yet, so an internal admin consumes the token rather than the request
silently disappearing. It is the one table in the identity group that is not
tenant-scoped: it is reachable only through `app.bypass_rls()`.

**`06-data-model.sql` is generated.** The ORM models are the source of truth;
that file and the Alembic migrations are both derived from them:

```bash
cd backend && uv run python -m scripts.dump_schema > ../docs/06-data-model.sql
```

Edit `app/models/*.py` and regenerate. Never hand-edit the SQL file, or the next
regeneration silently reverts the change.

## 6.2 Index justification

Indexes are only added where a named query needs them. If you cannot name the query, do not add the index.

| Index | Query it serves |
|---|---|
| `catalog_item_tenant_type_status_idx` (partial, `is_published`) | The core search: `WHERE tenant_id=? AND entity_type=? AND status='active'`. Partial, because archived/draft items are a small fraction and never searched by the agent. |
| `catalog_item_tags_gin_idx` (`gin attributes jsonb_path_ops`) | `@>` containment for structured filters. `jsonb_path_ops` is roughly 3x smaller than the default `jsonb_ops` and supports only `@>`, which is all we use. Expression indexes per hot key (`attributes->>'distance_m'`, price bounds) are added in P2 by the tourism pack once real query shapes exist — generic JSONB GIN alone will not use numeric ranges efficiently. |
| `catalog_item_name_trgm_idx` | Trigram name search for "the second one", typos and romanised names ("pagoda" vs "Golden Pagoda"). Requires `pg_trgm`, which is stock Postgres contrib, not a Supabase extension. |
| `catalog_item_external_ref_idx` (unique, partial) | Idempotent sync from a client's Laravel API and idempotent CSV re-import. This index is what makes "import twice is safe" true rather than aspirational. |
| `catalog_item_embedding_state_idx` | Re-index backlog: `WHERE embedding_state <> 'indexed'`. |
| `message_conversation_seq_idx` | Last-N memory fetch (`ORDER BY seq DESC LIMIT 8`) and the incremental summary update. `UNIQUE (conversation_id, seq)` already gives a btree; this is the same shape, kept explicit for clarity of intent. |
| `conversation_session_idx` | One lookup per turn to load the session. Unique constraint covers it. |
| `conversation_open_idx` (partial) | The "unanswered conversations" view in the client dashboard. Partial keeps the index proportional to open conversations, not all history. |
| `trace_tenant_created_idx`, `trace_conversation_idx` | Trace viewer default and per-conversation drill-down. |
| `trace_zero_result_idx`, `trace_failed_idx` (partial) | Content-gaps report and the failure queue. Both are sparse subsets, so partial indexes stay tiny while making these queries index-only. |
| `tool_call_name_idx`, `tool_call_failure_idx` | Which tool is slow or failing per tenant. |
| `usage_tenant_day_idx` (INCLUDE) | Budget enforcement sums today's tokens per tenant; `INCLUDE` carries the aggregated columns so the sum is index-only and never touches the heap. |
| `eval_case_safety_idx` | The runner must always select safety cases. Partial index makes "never sample these out" a database guarantee, not a code convention. |
| `lead_event_*`, `feedback_review_queue_idx` | Action analytics and the human review queue. |
| `content_gap_tenant_last_idx` + `UNIQUE (tenant_id, query_hash)` | Deduplicating repeated zero-result queries into one row with an occurrence counter. |

Deliberately **not** indexed: `created_at` on tables that are always filtered by `tenant_id` first (the composite serves it), and every `jsonb` path. Both would add write cost for no read win.

## 6.3 Column decisions worth defending

- **`uuidv7`-style time-sortable ids** where ordering matters (messages, traces, tool_calls) via `gen_random_uuid()` in v15; if we later want true uuidv7 we add it as a default on those columns in a migration. Rationale: random v4 PKs scatter B-tree inserts on `messages` and `traces`, which are the two highest-write tables in the system.
- **`visitor_hash` and `ip_hash`, never a raw IP.** We store `HMAC-SHA256(visitor_salt, ip + user_agent)` so we can recognise a returning visitor within a tenant without holding a personal identifier. Rotation of `visitor_salt` de-identifies all of it.
- **`price_state` + `price_as_of`.** The model can never set these. `live` without a `price_as_of` inside the pack's freshness window is treated as `stale` by the engine, not by the UI.
- **`search_text` denormalised.** Generated from name + headline + description + tag synonyms by the repository on write. Pinecone is fed this, so retrieval quality is improved by tagging (`synonyms` carries the Hinglish aliases like "sasta", "family hotel") rather than by a better embedding.
- **`attributes jsonb` plus a pack-declared filter schema.** The schema is the type safety: `VerticalPack.filter_schema` is a Pydantic model, and the repository validates extracted filters against it before building SQL. An unknown filter key is rejected, not silently passed to Postgres.
- **`embedding_version` on both `catalog_item` and `knowledge_chunk`.** Lets a model change be rolled out as: write v2 vectors alongside v1 in a new namespace, verify counts, flip `vector_index_state.generation`, then garbage-collect v1. No downtime, no mixed-model reads.

## 6.4 Portability (the "no direct Supabase" rule)

- Only `pgcrypto` and `pg_trgm` are required. Both are standard Postgres contrib available on any managed Postgres.
- No Supabase Auth, no Storage SDK, no Edge Functions, no proprietary RPC in core paths.
- RLS is standard Postgres. `current_setting('app.x', true)` is standard.
- Move off Supabase = change `DATABASE_URL`, run `alembic upgrade head`, point the app at the new host. Nothing else.
- **Environment separation without separate projects:** `DB_SCHEMA` setting, applied as `search_path` on connect (`sa_core,public`) and as `version_table_schema` for Alembic. Models declare no schema, so nothing in application code changes between environments. If you would rather have separate databases, this becomes configuration only.
- **Extensions are installed into `public`, not the environment schema.** `CREATE EXTENSION` without `WITH SCHEMA` lands in the first schema on `search_path`, which during a migration is the environment schema. Then a second environment has no `gin_trgm_ops` and its trigram index fails to build. The initial migration pins this explicitly.
- **Autogenerate sees exactly one schema.** `alembic/env.py` sets `search_path` to the environment schema alone with `include_schemas=False`. Without it, Alembic reflects the vendor tables in `auth`, `storage` and `realtime` and generates migrations that drop them. `public` is added back only inside the migration that needs the trigram opclass.

## 6.5 What is deliberately missing

- **No `plan`/`subscription`/`invoice` tables.** Deferred with the rest of billing. Quota columns live on `tenant`.
- **No per-vertical tables and no `hotel`/`doctor`/`product` tables.** `catalog_item.attributes` plus the pack schema.
- **No `channel`/`whatsapp_*` tables.** The `channel` column on `conversation`/`trace` plus the `ChannelAdapter` port is the seam; the tables arrive with the P6 implementation.
- **No raw prompt/response blob storage outside `trace`.** Langfuse holds long-form traces; Postgres holds the fields the product needs. If Langfuse dies we can still replay a turn.
- **No soft-delete columns except `tenant.deleted_at`.** Everything else uses explicit `status`/`is_active` so the state machine is visible in the schema rather than implied by a NULL.
