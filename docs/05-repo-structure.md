# (d) Repo structure

Keeping your three folders (D1) and adding only what earns its place.

```
smart-agent/
├── app.md
├── env.md                       # env contract (updated in P0 to match reality)
├── docs/                        # this design set
│   ├── 01-assumptions.md
│   ├── 02-architecture.md
│   ├── 03-decisions.md
│   ├── 04-risks.md
│   ├── 05-repo-structure.md
│   ├── 06-data-model.sql        # canonical DDL
│   ├── 06-data-model-notes.md
│   ├── 07-rls.sql
│   ├── 08-api-surface.md
│   ├── 09-agent-graph-spec.md
│   ├── 10-delivery-plan.md
│   ├── adr/                     # only for expensive-to-reverse decisions
│   └── runbooks/                # reindex, key rotation, incident
│
├── backend/                     # FastAPI. The only thing we build until P3.
│   ├── pyproject.toml           # exact pins, requires-python >=3.13,<3.14
│   ├── uv.lock
│   ├── .env.example
│   ├── .env                     # gitignored
│   ├── README.md                # bootstrap, run, migrate, test, seed
│   ├── Makefile
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/            # linear history; every migration has a downgrade
│   ├── app/
│   │   ├── main.py              # app factory, middleware, lifespan checks
│   │   ├── config.py            # settings + prod invariant validation
│   │   ├── logging.py
│   │   ├── errors.py
│   │   ├── container.py         # builds db/llm/kv/vectors/tracer once
│   │   │
│   │   ├── db/
│   │   │   ├── base.py          # DeclarativeBase, TimestampMixin
│   │   │   ├── session.py       # engine, sessionmaker, get_session dependency
│   │   │   └── rls.py           # set_tenant(): SELECT set_config('app.tenant_id', ...)
│   │   │
│   │   ├── models/              # SQLAlchemy ORM, one file per table group
│   │   │   ├── base.py
│   │   │   ├── tenant.py        # tenant, tenant_domain, api_key, refresh_token
│   │   │   ├── identity.py      # user, membership
│   │   │   ├── config_tables.py # vertical_pack, domain_profile, prompt_version,
│   │   │   │                    # vector_index_state
│   │   │   ├── catalog.py       # tag, catalog_item, catalog_item_tag
│   │   │   ├── knowledge.py     # knowledge_document, knowledge_chunk
│   │   │   ├── ingestion.py     # ingestion_job, ingestion_row
│   │   │   ├── conversation.py  # conversation, message
│   │   │   ├── tracing.py       # trace, tool_call, usage_record, content_gap
│   │   │   ├── outcomes.py      # lead, lead_event, feedback
│   │   │   ├── evals.py         # eval_case, eval_run, eval_result
│   │   │   └── audit.py
│   │   │
│   │   ├── schemas/             # Pydantic. API I/O + agent contracts.
│   │   │   ├── common.py        # Page, ErrorResponse, ProblemDetail
│   │   │   ├── auth.py
│   │   │   ├── tenant.py
│   │   │   ├── catalog.py
│   │   │   ├── knowledge.py
│   │   │   ├── conversation.py
│   │   │   ├── lead.py
│   │   │   ├── feedback.py
│   │   │   ├── evals.py
│   │   │   ├── understanding.py # TurnUnderstanding (see 09)
│   │   │   └── response.py      # AssistantResponse, Card, Action (see 09)
│   │   │
│   │   ├── services/            # business logic. ORM queries live here.
│   │   │   ├── tenants.py       # create, config, kill switch, origins
│   │   │   ├── api_keys.py      # issue, hash, verify, rotate, revoke
│   │   │   ├── auth.py          # password hashing, login, JWT issue, refresh rotation
│   │   │   ├── rbac.py          # role -> permission checks
│   │   │   ├── catalog.py       # search, get, availability, price state, upsert
│   │   │   ├── knowledge.py     # documents, chunks, retrieval
│   │   │   ├── retrieval.py     # postgres + pinecone + RRF + rerank
│   │   │   ├── conversations.py # session, memory, slots, summary
│   │   │   ├── messages.py
│   │   │   ├── traces.py        # write + read traces and tool calls
│   │   │   ├── usage.py         # metering, budgets, content gaps
│   │   │   ├── leads.py         # capture, events, forwarding
│   │   │   ├── feedback.py      # submit, review queue
│   │   │   └── audit.py
│   │   │
│   │   ├── agent/
│   │   │   ├── graph.py         # StateGraph wiring
│   │   │   ├── state.py         # AgentState TypedDict
│   │   │   ├── context.py       # AgentContext: session, tenant, pack, services
│   │   │   ├── budget.py        # token + step caps, loop detection
│   │   │   ├── streaming.py     # event emitter
│   │   │   ├── nodes/
│   │   │   │   ├── understand.py
│   │   │   │   ├── plan.py
│   │   │   │   ├── execute.py
│   │   │   │   ├── evaluate.py
│   │   │   │   ├── ask.py
│   │   │   │   ├── compose.py
│   │   │   │   └── finalize.py
│   │   │   ├── tools/
│   │   │   │   ├── registry.py
│   │   │   │   ├── search_catalog.py
│   │   │   │   ├── get_item.py
│   │   │   │   ├── check_availability.py
│   │   │   │   ├── get_contact.py
│   │   │   │   ├── capture_lead.py
│   │   │   │   ├── ask_user.py
│   │   │   │   ├── search_knowledge.py
│   │   │   │   └── handoff_to_human.py
│   │   │   └── prompts/
│   │   │       ├── assembler.py
│   │   │       └── fragments/  # core_behavior.md, safety.md, honesty.md
│   │   │
│   │   ├── packs/
│   │   │   ├── base.py          # VerticalPack class + PackContext
│   │   │   ├── registry.py
│   │   │   ├── tourism/
│   │   │   ├── steel_trader/
│   │   │   └── medical/
│   │   │
│   │   ├── llm/
│   │   │   ├── base.py          # LLMClient protocol, shared usage + JSON handling
│   │   │   ├── groq_client.py
│   │   │   ├── openai_client.py
│   │   │   ├── gemini_client.py
│   │   │   └── router.py        # failover + circuit breaker
│   │   │
│   │   ├── integrations/
│   │   │   ├── pinecone_client.py   # hosted embed, query, rerank
│   │   │   ├── kv.py                # KvStore: redis backend or in-memory backend
│   │   │   ├── tracing.py           # Tracer: langfuse backend or no-op backend
│   │   │   └── storage.py           # local disk now, S3 later
│   │   │
│   │   ├── api/
│   │   │   ├── deps.py          # tenant resolution, admin auth, rate limits, budgets
│   │   │   ├── middleware.py
│   │   │   └── routers/
│   │   │       ├── health.py
│   │   │       ├── public.py    # widget: session, config, stream, feedback, leads
│   │   │       ├── admin.py     # tenants, catalog, knowledge, leads, conversations
│   │   │       ├── internal.py  # traces, playground, evals, jobs, kill switch
│   │   │       └── ops.py       # metrics, retention, reindex
│   │   │
│   │   └── jobs/
│   │       ├── scheduler.py     # periodic tasks, single-worker lease
│   │       ├── prune_chats.py
│   │       ├── reindex.py
│   │       └── ingest.py
│   │
│   ├── scripts/
│   │   ├── bootstrap_tenant.py  # idempotent tenant + keys + pack + demo data
│   │   ├── generate_types.py    # OpenAPI -> packages/shared-types
│   │   └── verify_env.py        # preflight: keys, DB, index reachability
│   │
│   └── tests/
│       ├── conftest.py          # settings, db, tenant A/B, kv, fake llm
│       ├── unit/
│       ├── integration/         # real Postgres
│       ├── contract/            # OpenAPI snapshot + response contract
│       ├── security/
│       │   ├── test_tenant_isolation.py
│       │   ├── test_prompt_injection.py
│       │   └── test_hallucination.py
│       └── architecture/
│           └── test_layering.py
│
├── packages/
│   └── shared-types/            # GENERATED TS types from the backend OpenAPI
│       └── src/generated/       # never hand-edited; CI fails on drift
│
├── client-admin/                # existing Next.js — client dashboard (P4)
└── super-admin/                 # existing Vite -> Next.js internal admin (P3)
```

## 5.1 Why this deviates from `apps/*`

- **Your three folders stay.** See D1. `packages/shared-types` is a sibling rather than inside `backend/` because two frontends import it.
- **`models/`, `services/`, `schemas/` instead of `domain/`, `ports/`, `adapters/`, `engine/`, `repositories/`.** Five layers was over-engineered for this. Now: ORM models, Pydantic schemas, service functions. A service function that needs the LLM client receives it as an argument.
- **No `ports/` package.** Two interfaces exist (`LLMClient`, `KvStore`) plus one-method interfaces for Pinecone, tracing and storage, and they live in the module they serve. A directory of Protocols nobody reads is not clarity.
- **No `infra/` yet.** D5 removed Docker. It appears when there is something to put in it.
- **No `packages/widget` yet.** One self-contained bundle in P3; CDN paths `/v1`, `/v2` handle versioning.
- **Single service, not microservices.** One deployable through P4.

## 5.2 Readability rules we hold ourselves to

- No function longer than roughly 40 lines. If it is longer, it is doing two things.
- No `Any` in a signature unless we are genuinely handling vendor payloads.
- No nested classes, no metaclass, no `__init_subclass__`, no descriptor tricks.
- No generic base class shared by unrelated models. `TimestampMixin` is the only one, and it is three columns.
- Explicit names over cleverness: `tenant_id` not `tid`, `catalog_item` not `Item`, `search_catalog` not `srch`.
- Every service function that touches tenant data takes `tenant_id` as its first argument. No exceptions, no context objects, no globals.
