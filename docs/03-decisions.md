# (b) Decisions and trade-offs

Where I disagree with the brief, I say so here.

## 3.0 Your rule: ORM for queries, readable code

Recorded as a hard constraint, not a preference:

- **Every runtime query goes through the SQLAlchemy 2 ORM** — `select()`, `insert()`, `update()`, `delete()`, `.where()`, joins, `selectinload`. No `text()` SQL strings for business data, in services or in the agent. Where a SQL-only construct is genuinely needed (an expression index predicate, `set_config`, a bulk `UPDATE ... FROM`), it is written as a SQLAlchemy expression or a single named, commented helper — never an inline string scattered through logic.
- **Migrations are DDL.** Alembic has to emit SQL. That is the one place raw SQL lives, plus `07-rls.sql`, which is pure Postgres DDL and is mirrored exactly by a migration.
- **No over-abstraction.** No `ports/` package, no generic repository base class, no metaclass, no plugin registry with dynamic imports, no 40-line abstract base classes. `packs/registry.py` is a plain dict lookup. `container.py` wires dependencies once.
- **Services are plain functions with explicit arguments.** `def search_catalog(session, tenant_id, entity_type, filters)`. No unit-of-work abstraction, no session-in-context-manager gymnastics, no implicit context.
- Interfaces exist only where we really swap things: `LLMClient`, `KvStore`, and one-method interfaces for Pinecone, tracing and storage. That is five, not twelve.

## 3.1 Changes I am making to your stated choices

| Your choice | My change | Why |
|---|---|---|
| `apps/api`, `apps/web`, `packages/*` monorepo | Keep `backend/`, `client-admin/`, `super-admin/` as siblings; add `packages/shared-types` only | You have real code in the two frontends already. Moving them now churns working files for zero backend benefit. The only thing the monorepo would actually buy us is generated API types, and that one directory gets that. Deviation cost is near zero; doing it later is a 20-minute `git mv`. |
| "Redis for rate limiting/session cache/semantic cache (propose and justify)" | Redis behind `KvPort`, with an in-memory adapter when `REDIS_URL` is unset | You said no extra infra now. Shipping Redis-only code would mean the app cannot run today. Two adapters means dev runs with zero setup and prod runs correctly, and the health endpoint tells you which one you are on. |
| Pinecone: "one namespace per tenant, metadata filters; use Pinecone hosted embeddings" | Namespace per tenant **plus** a mandatory `tenant_id` metadata filter on every query | The namespace alone is a single point of failure: one missing namespace argument leaks another tenant's data. Belt and braces, and the filter is nearly free. |
| "A cheap fast model for understanding and a stronger model for final generation" | Same split, but the *understanding* call is a discrete non-streaming structured call and the *generation* call streams | Groq does not support streaming with structured outputs. Making understanding discrete also lets me cache it and budget it independently, which is where your cost and your p99 actually live. |
| "evals must run on the production model too", "block deploys on regression" | Same, but eval runs are **sampled** and gated on a fixed golden subset | A 100-case eval on the prod model on every PR costs real money and takes minutes. Plan: full golden set nightly + on release branches, 20-case fast subset on every PR, and a hard gate only on the subset plus all safety cases. Also: 50-100 queries is the *target*; we start at 15 per tenant and grow it as real zero-result queries arrive. |
| "medical pack ... Ship last" plus "minimal chat retention, DPDP-aware" | Agree, and add a hard technical control: a `pii_redaction` step before any text reaches a provider | You cannot fix a DPDP problem after the fact. Redaction runs on user message text before the provider call, with the raw text retained only under the tenant's retention policy. This is P6 work, designed in P1, not bolted on. |
| "token budgets" as quota enforcement | Per-turn hard cap enforced in the engine, not just checked by the gateway | The gateway sees one request; the engine sees eleven LLM calls in a turn. A cap the gateway cannot enforce is not a cap. |

## 3.2 Decisions I am asking you to accept

**Redis choice: managed Redis over `redis-py` async client, single node with `maxmemory-policy noeviction`.**
Rate limiting correctness depends on `INCR` + `EXPIRE` atomicity, which needs `SET key val NX EX` or a Lua script; no eviction, because evicting a rate-limit counter silently disables rate limiting. No Redlock: I use a single `SET NX` lease for job leadership, which is sufficient for one primary and degrades safely (two workers might both run a prune job, which is idempotent).

**Observability: Langfuse, wrapped.** Reason it is the industry default here: native LangGraph callback surface, prompt versioning with linked prompt IDs, cost and latency per generation, dataset + experiment primitives that are exactly what the eval harness needs, and MIT-licensed self-hosting so it can run at zero cost. LangSmith is better on eval ergonomics but is SaaS-only and ships prompt content to a US vendor, which is a hard problem for a medical tenant under DPDP. The port means this is reversible.

**Auth: portable JWT + argon2id.** HS256 access (30 min) + rotating refresh (14 days, hashed in DB, reuse detected = full family revoke). Passwords in argon2id with per-user salt. Roles: `internal_admin` (all tenants, no membership row needed), `owner` and `staff` (membership rows scoped to a tenant). Service accounts: `api_keys` with scopes, so a client's Laravel backend can call the server API without a user. We do **not** put tenant lookup in the JWT beyond `tenant_id` for staff; scope is re-checked against the DB on each admin call so a revoked membership takes effect immediately rather than after token expiry.

**Vector + retrieval: hybrid, Postgres-first.**
Structured filters run in Postgres (`catalog_items.attributes` jsonb with GIN + expression indexes per pack). Semantic recall runs in Pinecone. Merge with reciprocal-rank-fusion, then rerank the top slice with Pinecone hosted `bge-reranker-v2-m3`. Order matters: Postgres is the authority for *what matches the constraints*, Pinecone is for *what this means*, reranker decides the final order. Never trust Pinecone for existence or price.

**Embedding model: `multilingual-e5-large` (1024-d, Pinecone hosted).**
`llama-text-embed-v2` is documented for 8 languages including Hindi, but our queries are code-switched Hinglish ("pagoda ke paas riverside stay under 2k"), which is a harder distribution than clean monolingual text. `multilingual-e5-large` is trained on mixed-language data and is the same 1024 dimensions, so it is a drop-in for the existing index dimension. Trade-off: I am choosing on priors, not measurement. P2 exit criteria include a 40-query Hinglish retrieval A/B; if `llama-text-embed-v2` wins, switching is a re-index plus one config line, because text lives in Postgres.

**Two LLM calls minimum per turn, no single mega-prompt.**
Separating understanding from generation is what makes "the LLM never invents a price" enforceable: understanding may only produce filter intents and item IDs, and the answer is hydrated from the DB after generation. It also means the fast model can be swapped or downgraded independently, and understanding can be cached.

**Item IDs, never item payloads, cross the model boundary.**
Generation receives a compacted, pre-rendered view of items (id, name, price state, 1-line attributes, phone/wa link target). The frontend receives hydrated objects from the server. The model never emits a phone number, URL or price into the response body; the response contract references `item_ids` and the server attaches the payload. This is the single most important anti-hallucination control and it costs one extra serialization step.

**Kill switch and CORS live in the gateway, not in middleware sprinkled everywhere.**
One decorator dependency (`require_tenant`) does: key resolve -> origin check -> kill switch -> rate limits -> budget check -> `SET LOCAL app.tenant_id`. Anything that touches tenant data goes through it. Enforceable in review and testable.

## 3.3 Trade-offs I am knowingly accepting

| Trade-off | Cost | Why acceptable now |
|---|---|---|
| Single shared DB for all tenants | One noisy neighbour could affect all tenants; a bad query is everyone's problem | Per-tenant DB is operationally absurd at our scale (single-digit tenants). Index and pool isolation, plus per-tenant rate limits, address the real risk. Revisit at ~50 tenants. |
| jsonb `attributes` instead of typed columns | No column-level type safety; needs a pack-declared filter schema to validate | Per-vertical tables would make adding a pack a migration plus core code changes, which violates the "new vertical = one pack" rule. The pack's filter schema is the substitute for column types. |
| In-memory KV in dev | No cross-process limits, no shared cache | Zero-setup dev. Health endpoint makes it visible. Never enable in prod: startup refuses if `APP_ENV=production` and `REDIS_URL` is unset. |
| Pinecone hybrid retrieval | Two systems to keep consistent | You chose Pinecone. Postgres remains authoritative and re-index is a script, so the blast radius of a Pinecone problem is degraded recall, not wrong data. |
| Langfuse mirrors traces to Postgres | Double writes, ~2 extra inserts per turn | Langfuse will eventually be renamed, migrated or self-hosted. Eval and trace-viewer correctness must not depend on that. Postgres rows also let us delete traces per tenant for GDPR/DPDP without vendor cooperation. |
| Evals sample rather than run everything per PR | A regression in an unsampled case can reach staging | Safety cases (injection, hallucination, isolation, refusal) are never sampled out. Golden set runs nightly and pre-release. |
| SSE over WebSocket for streaming | One-way only; reconnection needs `Last-Event-ID` | The agent only streams server->client. SSE gives automatic reconnect, proxy friendliness and trivial curl testing. Reconnection replays from `Last-Event-ID`. WebSocket added later only if a channel (WhatsApp) needs it. |

## 3.4 Things that cannot be made zero-setup

Being blunt, because this is where projects like this die:

1. **Data onboarding is the real product.** A tourism assistant is only as good as its catalog. Mapping their messy spreadsheet into `catalog_items` with correct tags (`riverside`, `veg_only`, `senior_friendly`, `distance_to_landmark`) is manual expert work. The LLM column-mapping suggestion reduces the typing; it does not remove the judgement. Budget real days per tenant.
2. **Contacts and working hours must be real** or the fallback path (WhatsApp to a manager) is useless.
3. **Pinecone namespaces and index creation** are one command, but re-embedding a whole catalog after a model change is billable compute and needs a maintenance window.
4. **Golden sets cannot be auto-generated meaningfully.** We can mine real zero-result queries and low-rated conversations as candidates, but a human must write the expected behaviour. 15 cases to start, 50+ before calling a tenant production-ready.
5. **Compliance review for medical is not optional** and is not something I can do for you.
