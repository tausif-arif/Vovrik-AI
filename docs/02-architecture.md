# (a) Architecture

Three deployable processes, one database, one vector index. `backend/` is the only one that matters until P3.

## 2.1 System context

```mermaid
graph TB
    subgraph clients[Client surfaces]
        W[Widget on client site<br/>Laravel / any CMS]
        HP[Hosted chat page<br/>tenant site, no dev needed]
        CA[client-admin<br/>Next.js]
        SA[super-admin<br/>Next.js]
    end

    subgraph api[backend/ - FastAPI]
        GW[Gateway<br/>origin + public key + session JWT]
        AG[Agent runtime<br/>LangGraph]
        AD[Admin API<br/>RBAC staff/internal_admin]
        OPS[Ops endpoints<br/>traces, evals, jobs]
    end

    subgraph stores[State]
        PG[(Supabase Postgres<br/>RLS, tenant_id everywhere)]
        PC[(Pinecone<br/>index agent_platform<br/>namespace per tenant)]
        RD[(Redis<br/>rate limits, cache, locks)]
        LF[(Langfuse<br/>traces + evals)]
    end

    subgraph providers[Providers]
        GRQ[Groq - dev]
        OAI[OpenAI - prod]
        GEM[Gemini - prod]
    end

    W -->|POST /v1/widget/session| GW
    HP --> GW
    GW -->|SSE /v1/agent/stream| AG
    AG --> PG
    AG --> PC
    AG --> RD
    AG --> GRQ
    AG -.failover.-> OAI
    AG -.failover.-> GEM
    AG --> LF
    CA -->|cookie session BFF| AD
    SA -->|cookie session BFF| AD
    AD --> PG
    AD --> LF
    OPS --> PG
```

## 2.2 Request path for one widget turn (the hot path)

```mermaid
sequenceDiagram
    autonumber
    participant W as Widget
    participant G as Gateway
    participant A as Agent graph
    participant L as LLM provider
    participant D as Postgres (RLS)
    participant V as Pinecone
    participant R as Redis
    participant T as Tracer

    W->>G: POST /v1/widget/session (public key, origin)
    G->>D: resolve tenant by key hash
    D-->>G: tenant_id, origins, kill switch, quotas
    G->>R: rate limit ip+session+tenant
    G-->>W: session JWT (tid, sid, 30 min)

    W->>G: POST /v1/agent/stream (Bearer session JWT)
    G->>G: verify JWT, set app.tenant_id
    G->>R: semantic cache lookup
    alt cache hit
        G-->>W: cached SSE replay
    else miss
        G->>A: run turn
        A->>T: start trace
        A->>L: understand (fast model, structured)
        L-->>A: TurnUnderstanding
        A->>A: resolve references from memory, merge slots
        par parallel tool calls
            A->>D: search_catalog (structured filters)
            A->>V: search_knowledge / semantic recall
        end
        A->>A: merge + rerank, evaluate quality
        alt weak results and relaxable constraints
            A->>D: relaxed search
        else weak results and a material gap
            A->>L: ask_user (one question, options)
        end
        A->>L: compose answer (strong model if complex)
        L-->>A: tokens + prose
        A->>D: hydrate item IDs, persist messages, usage
        A->>R: write semantic cache entry
        A->>T: span everything, attach cost
        A-->>G: token stream
        G-->>W: SSE (status, delta, card, action, done)
    end
```

**Degradation guarantee.** Every edge into the response path has a fallback that produces a *useful* response, never an exception to the browser:
LLM down -> no streamed prose, but contact actions + WhatsApp/call from tenant config.
Pinecone down -> knowledge search returns `[]`, catalog search (Postgres) still answers.
Redis down -> rate limiting fails **open** with a warning metric, cache bypassed.
Postgres down -> 503 with `retry_after`, widget renders contact actions from its last-known config.

## 2.3 Code layout (deliberately flat)

Plain, readable Python. No clever abstractions, no metaprogramming, no generic base classes.

```
app/
  main.py       ASGI app, middleware, startup checks
  config.py     settings (pydantic-settings)
  logging.py    structlog setup
  errors.py     error classes -> HTTP status, in one place
  container.py  builds shared objects once (db, llm, kv, vectors, tracer)
  db/           engine, session, rls helper
  models/       SQLAlchemy ORM models, one per table
  schemas/      Pydantic models: API request/response + agent contracts
  services/     business logic (tenants, auth, catalog, knowledge,
                conversations, leads, feedback, usage, evals, traces)
  agent/        graph, nodes, tools, prompts, memory, streaming
  packs/        vertical packs (tourism, steel_trader, medical)
  llm/          provider clients + the failover router
  integrations/ pinecone, redis + memory kv, langfuse + noop, local storage
  api/          FastAPI routers and dependencies
  jobs/         cron-style tasks
```

Three rules, and that is the whole architecture:

1. **All queries go through the ORM.** SQLAlchemy 2 `select()` / `insert()` only. No `text()` SQL strings for business queries, in services or in the agent. Alembic migrations use DDL (unavoidable, that is what migrations are) and one `app.set_config` helper for `SET LOCAL`, which is a session directive rather than a query.
2. **Service functions take what they need as arguments.** No global state, no service locator inside business logic. `container.py` wires things together at startup and FastAPI dependencies hand them to routers.
3. **Only two things are swappable, so only two abstractions exist:** the LLM provider (openai / gemini / groq) and the key-value store (redis / in-memory). Everything else is a concrete class. Pinecone, tracing and storage are concrete classes behind a one-method interface each, because they are the things we may replace.

A small import-boundary test keeps `agent/` and `services/` free of vendor imports. No extra tooling.

## 2.4 Tenancy resolution (the security core)

```mermaid
graph LR
    A[Request] --> B{Which auth?}
    B -->|X-Widget-Public-Key| C[Hash with pepper<br/>lookup by key_prefix]
    C --> D[tenant row + origins + kill switch]
    D --> E[SET LOCAL app.tenant_id = uuid<br/>on the request transaction]
    B -->|Bearer admin JWT| F[Verify signature + role<br/>membership check]
    F --> E
    E --> G[RLS policies apply<br/>FORCE ROW LEVEL SECURITY]
    G --> H[ORM adds tenant_id filter too]
```

Two independent mechanisms, both must agree:
1. **Application level** — `TenantContext` is a dependency-injected value; every service function takes `tenant_id` as its first argument, so it cannot be forgotten by accident.
2. **Database level** — `FORCE ROW LEVEL SECURITY` on every tenant table, policies reading `current_setting('app.tenant_id', true)`. A forgotten `WHERE tenant_id = ...` in raw SQL still returns zero rows.

`tenant_id` is never read from a request body. The only sources are the resolved key and the verified token claim. `tests/security/test_tenant_isolation.py` proves it three ways: API-level cross-tenant read, ORM-level cross-tenant read, and raw-SQL cross-tenant read with the tenant context set to A.

## 2.5 Data ingestion and re-indexing

```mermaid
graph LR
    subgraph sources
        CSV[CSV / Sheet]
        HTTP[Client HTTP API<br/>e.g. Laravel]
        MAN[Manual entry in dashboard]
    end
    subgraph p2[P2 pipeline]
        NORM[Normalise to StagedItem]
        MAP[LLM column mapping<br/>human confirms]
        QC[Validation + dedupe + status]
        PG[(Postgres: catalog_items<br/>source of truth)]
        JOB[ingestion_jobs]
    end
    subgraph vectors
        EMB[Pinecone hosted inference<br/>multilingual-e5-large]
        IDX[(Pinecone<br/>agent_platform)]
    end

    CSV --> NORM
    HTTP --> NORM
    MAN --> NORM
    MAP --> NORM
    NORM --> QC --> PG
    QC --> JOB
    PG -->|reindex script only| EMB --> IDX
    IDX -->|query only at runtime| AG[agent]
```

Postgres is the source of truth for the *text* of every item and every knowledge chunk. Pinecone holds vectors plus a small metadata projection only. Changing embedding model or re-indexing is `python -m app.jobs.reindex --tenant <id> --full`, never a data migration.

## 2.6 Observability (free-first)

`TracingPort` with three adapters:
- `LangfuseTracer` — configured by `LANGFUSE_HOST` + keys. Identical code path against OSS self-hosted (zero cost) or the free cloud tier.
- `NoopTracer` — active when keys are absent. Every span call is a no-op, so nothing breaks and nothing is imported.
- (P4) `LangSmithTracer` — same port, additive only.

Engine code never imports langfuse. Every turn writes a durable `traces` row regardless of tracing backend, because the admin trace viewer and the eval harness read **our** tables, not Langfuse. Langfuse is a mirror for humans, Postgres is the system of record for machines. That is deliberate: it keeps evals and the trace viewer working when Langfuse is down or unmigrated.
