# Step 1 — Live-verified facts, your decisions, my assumptions

Written 2026-10-01 against the real environment, not from memory.

## 1.1 Live-verified facts

| Fact | How verified | Consequence |
|---|---|---|
| Groq key works. `/openai/v1/models` returns exactly: `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `openai/gpt-oss-safeguard-20b`, `qwen/qwen3.8-27b`, `allam-2-7b`, whisper, prompt-guards | live API call | Dev model pins must come from this list. Llama and Mixtral are **gone** from this key's catalogue, so any plan naming `llama-3.3-70b-versatile` is wrong. |
| Groq strict structured outputs (`strict: true`, constrained decoding) support only `openai/gpt-oss-20b` and `openai/gpt-oss-120b`. Streaming + tool use are not supported with structured outputs | `console.groq.com/docs/structured-outputs` | The understanding step must not *depend* on provider strict mode. We use validated-parse + bounded repair everywhere (see 08 §6). This is also why the agent's *final answer* streams as prose while the *understanding* step is a discrete structured call. |
| Pinecone index `agentknowledge`: 1024-d, cosine, hosted `llama-text-embed-v2`, `us-east-1/aws`, 2 stray vectors in `default` and `__default__` namespaces | `describe_index_stats` | Not reusable as-is: default namespaces hold non-tenant data, and `llama-text-embed-v2` is weaker on Hinglish code-switch. New index `agent_platform` planned in P2. Left untouched for now. |
| Pinecone hosted models: `llama-text-embed-v2` (1024), `multilingual-e5-large` (1024), `pinecone-sparse-english-v0`; rerankers `bge-reranker-v2-m3`, `cohere-rerank-4-fast`, `pinecone-rerank-v0` | `GET /models` | Embeddings **and** reranking both come from Pinecone. `bge-reranker-v2-m3` is multilingual, which is what Hinglish needs. No extra vendor. |
| Supabase reachable: `db.yrtcxbvdzagvzurgbvtv.supabase.co:5432/postgres`, user `postgres` | TCP connect | Migrations and dev runs work today. |
| `pinecone==10.0.0`: `PineconeAsyncio`, `IndexAsyncio`, `indexes.create_index_for_model`, `inference` | installed, introspected | Async SDK for search; hosted inference for embed + rerank. |
| `langfuse==4.16.0` is OpenTelemetry-based: `Langfuse(base_url=..., tracing_enabled=...)`, `start_observation`, `update_current_generation`, `get_client`, `create_dataset`, `run_experiment`, `create_score` | installed, introspected | We wrap it behind a port; no engine code imports langfuse. |
| `langgraph==1.2.12`: `StateGraph(state_schema, context_schema=...)`, `add_node(..., retry_policy=, error_handler=, timeout=)`, `compile(checkpointer=)` | installed, introspected | The graph spec in 08 targets this exact API. |
| Every pinned dependency has a CPython 3.13 wheel | `uv venv --python 3.13` + full install | `requires-python = ">=3.13,<3.14"`. Not targeting the macOS system 3.14: wheel coverage there is not guaranteed and CI must match prod. |
| FastAPI 0.142.2, Pydantic 2.13.5, SQLAlchemy 2.1.1, Alembic 1.20.0, redis-py 8.1.0, openai 3.22.1, google-genai 2.26.0, groq 1.7.0, structlog 26.1.0, pytest 9.1.1, ruff 0.16.9 are current latest on PyPI | `pypi.org/pypi/<pkg>/json` | Pins in `backend/pyproject.toml` are real, not invented. |

## 1.2 Your decisions

| # | Decision |
|---|---|
| D1 | Keep the three sibling folders: `backend/` (FastAPI), `client-admin/` (Next.js), `super-admin/` (Next.js later). No `apps/*` monorepo move. |
| D2 | Pinecone for hosted embeddings and vector search. No pgvector. |
| D3 | Langfuse for observability, and it must be able to run at zero cost. |
| D4 | Auth = portable JWT (HS256) + argon2id. No Supabase Auth. |
| D5 | No Docker Compose, no extra local infra now. Supabase is the DB. Redis and object storage are future scope. |

## 1.3 Assumptions I am building on

Change any of these and I will adjust before writing more code.

- **A1 — Redis must not block dev.** D5 removes Redis, but Redis is in the fixed prod stack. Every Redis use sits behind `KvPort` (`incr_with_ttl`, `get`, `set`, `delete`, `lpush`). Two adapters ship in P0: `RedisKvAdapter` (prod) and `InMemoryKvAdapter` (dev/CI, TTL-accurate, single process). `REDIS_URL` unset means in-memory, and `/health/ready` reports `kv=inmemory` so degradation is visible, never silent. **Known cost:** dev has no cross-process rate limiting. Fine for one uvicorn worker, wrong for prod, hence the health signal.
- **A2 — One Supabase DB, env-separated by Postgres schema.** `sa_core`, `sa_agent`, `sa_ops` in the same database, selected by `APP_ENV` (`sa_core` in dev, `sa_core_staging` in staging). Cheaper than separate Supabase projects and still keeps staging data out of dev. If you prefer genuinely separate databases, this becomes config only.
- **A3 — No money logic at all.** No billing, no paid tiers, no feature gating. Every capability is enabled for every tenant. Quotas and rate limits still exist (they are security and abuse controls, not business logic) but default to a high ceiling and are per-tenant overridable.
- **A4 — Cost discipline where it is free.** Langfuse: no cloud dependency required, code works with the OSS self-hosted endpoint and the free cloud tier identically, and degrades to a no-op tracer when keys are absent. Pinecone: the new index is not created until P2, so P0 costs nothing.
- **A5 — `super-admin` is Vite now, Next.js later.** I do not touch it before P3. Note this is a real port (routing, data layer, auth), not a directory rename.
- **A6 — Groq is dev/test only.** Production provider is config, not code. `openai` and `gemini` adapters both exist from P0 so failover is real and unit-tested, not hypothetical.
- **A7 — Single database, shared schema, `tenant_id` everywhere.** Not one database per tenant. Cheaper to operate at our scale, and the RLS isolation test in P0 proves it holds.
- **A8 — Object storage deferred.** Uploads go through `BlobStorePort`: local filesystem adapter now, S3-compatible adapter later. No Supabase Storage SDK in core paths, per your "no direct Supabase" rule.
- **A9 — Retention is a number, not code.** 90-day chat retention default, per-tenant override, enforced by a job we own. Medical tenants will need far lower; that is config.
- **A10 — Launch languages: English + Hindi/Hinglish.** The register/language detection is in the understanding step from day one; adding a language is a prompt fragment and a locale list, not a code change.

## 1.4 Still open (non-blocking, I will default and you can override)

| # | Question | Default I will implement |
|---|---|---|
| Q1 | Pinecone namespace strategy: one namespace per tenant (`tenant_<uuid>`) or a single namespace with `tenant_id` metadata filter? | Namespace per tenant **and** a mandatory `tenant_id` metadata filter as defence in depth. Namespace gives a hard blast-radius boundary; the filter catches a namespace mix-up. |
| Q2 | Retention enforcement: in-process scheduler or external cron? | `KvPort`-backed leader lock + a periodic in-process task, plus a documented `python -m app.jobs.prune` entry point so an external cron can replace it with no code change. |
| Q3 | Should the widget session JWT be symmetric (HS256) like the admin tokens, or asymmetric (EdDSA)? | HS256 for P0, behind a `TokenSignerPort` so EdDSA is a config swap later. Symmetric is fine because the same service both issues and verifies. |
| Q4 | Per-tenant rate limit dimensions: IP, session, tenant only? | IP + session + tenant, with the tenant dimension shared across a tenant's sessions (that is the one that protects us from a distributed flood). |
| Q5 | Do you want the playground/eval endpoints exposed in dev only, or always (behind internal-admin role)? | Always, behind the `internal_admin` role. Dev-only exposure is how these end up public in prod. |
