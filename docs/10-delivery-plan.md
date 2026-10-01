# (h) Phased delivery plan

Each phase ships something usable. No phase contains placeholder code. I do not start a phase until you confirm the previous one.

## P0 — Foundations (backend only)

Scope: the monorepo-free backend skeleton, tenancy, auth, gateway, provider layer, observability, CI.

- `pyproject.toml` with exact pins, `uv.lock`, `Makefile`, `.env.example`, `README.md`
- `config.py` with production invariant validation (fails to boot on misconfiguration)
- Alembic: initial migration mirroring `docs/06-data-model.sql` exactly, plus the RLS migration mirroring `docs/07-rls.sql`, both with working downgrades
- ORM models for all 32 tables; every query a `select()` statement
- `db/rls.py`: `set_tenant(session, tenant_id)` via `set_config`, applied by a dependency per request
- Auth: argon2id passwords, HS256 access + rotating refresh with reuse detection, login/refresh/logout, RBAC (`owner`/`staff`/`viewer`/`internal_admin`)
- API keys: issue `pk_live_*` / `sk_live_*`, HMAC hash with pepper, verify, rotate, revoke
- Gateway: `POST /v1/widget/session` with key + origin + kill switch, widget session JWT, per-IP/session/tenant rate limits, CORS per tenant
- LLM layer: `LLMClient` for groq / openai / gemini, shared usage accounting, failover router with a circuit breaker, `FakeLLMClient` for tests
- KV: `KvStore` with redis and in-memory backends; rate limiting works with no Redis
- Tracing: `Tracer` with langfuse and no-op backends; every turn writes a `trace` row regardless
- `/health/live`, `/health/ready`, `/metrics`; structured logging with request id
- Error taxonomy -> RFC 9457 problem responses
- Tests: unit, integration against real Postgres, **the tenant isolation test (3 ways)**, rate limit tests, auth tests, provider failover test
- CI: ruff, mypy, pytest on every push

Exit criteria: a widget can open a session and receive a streamed turn against seeded data; tenant A cannot read tenant B by any of the three paths; killing Redis or LLM still returns a contact action; migrations up and down cleanly on a fresh database.

Deliberately deferred: catalog search, Pinecone, the full tool set, the widget, admin screens.

## P1 — Agent core on tourism

- LangGraph wiring: `understand -> plan -> execute -> evaluate -> relax/ask -> compose -> finalize`
- `TurnUnderstanding` and the response contract as Pydantic, with the engine-side rule checks
- Prompt assembler + versioned fragments + core/safety/honesty fragments
- Tourism pack: entities, filter schema, relaxation order, action policy, card types
- Tools: `search_catalog`, `get_item`, `get_contact`, `ask_user` (the minimum that answers a real turn)
- Memory: last-N, rolling summary, slots, reference resolution
- Streaming with status events
- Traces written for every turn, visible via the internal trace endpoint
- Playground endpoint (no session, no persistence)
- Injection and hallucination test suites

Exit criteria: 15 golden queries answered in en/hi/hinglish; zero invented prices across the set; injected instructions in catalog text ignored; a deliberately broken Pinecone-less path still answers.

## P2 — Catalog, ingestion, DataSource, Pinecone, feedback

- Catalog CRUD APIs, `search_text` generation, price/availability state resolution and freshness
- `DataSource` implementations: Postgres (default), staged CSV, external HTTP API (the Laravel case)
- Pinecone: create `agent_platform` with hosted embeddings, per-tenant namespaces, hybrid retrieval with RRF, hosted reranking
- Reindex job and runbook; Hinglish retrieval A/B on 40 queries to settle the embedding model
- Ingestion: CSV upload, LLM column mapping with human confirmation, tag suggestions, preview, run, idempotent re-import
- Feedback submission, review queue, content-gaps report
- Leads: capture, action events, WhatsApp forwarding with a prefilled message built from the conversation's filters
- Usage metering, budgets, per-tenant cost views

Exit criteria: a tenant's CSV produces searchable items and a knowledgeable agent; importing the same CSV twice changes nothing; a Hinglish query retrieves the right item; every action click appears in the leads view.

## P3 — Widget, hosted page, internal admin

- Widget: framework-agnostic web component, Shadow DOM, themed from tenant config, versioned CDN path
- Three chip layers, rotating placeholders, feedback trigger at natural endpoints, privacy notice
- Hosted chat page per tenant
- Internal admin: tenants, traces viewer, playground, cost per tenant, review queue, kill switch, eval runs
- `super-admin` ported from Vite to Next.js (App Router, TanStack Query, Zustand, Tailwind, following `RULES.frontend.md` and `DESIGN.md`)
- Shared types generated from OpenAPI

Exit criteria: embed snippet works on a real page; widget degrades gracefully when the API is down; an internal admin can find any turn and read its tool calls.

## P4 — Client dashboard, onboarding, evals in CI

- `client-admin` built out: catalog CRUD, CSV import with the mapping UI, contacts/hours, branding with live preview, conversations, content gaps, embed snippet, usage
- Onboarding flow: choose pack, import data, set contacts, test in playground, go-live checklist
- Golden sets per tenant (grown to 50+ from mined real queries)
- Eval runner + LLM judge, executed against Groq and the production provider, gating CI
- Retention enforcement job, per-tenant export/delete

Exit criteria: a new tenant goes from nothing to live without writing code; CI blocks a prompt change that regresses the golden set.

## P5 — Second tenant, different vertical (steel trader)

The point of this phase is to break the abstraction. Steel trader exposes everything the tourism pack let slide: B2B buyers, no "browse", structured RFQs, no prices at all, quantity and spec filters, and a user who wants a quote forwarded, not a recommendation.

- Steel pack with `request_quote` as the default action and no AI-quoted prices
- Structured RFQ capture with validation and forwarding
- Whatever core changes this exposes get made here, once, in `engine/` or `packs/`, never in the tourism pack

Exit criteria: the steel tenant is configured entirely from data and prompts. Any code change that mentions a vertical name is a design bug to be fixed in core first.

## P6 — WhatsApp channel, then medical (after compliance review)

- `ChannelAdapter` implementation for the WhatsApp Meta Cloud API webhook: inbound message, outbound text, media, 24-hour window handling, and session mapping
- Mobile WebView/SDK channel reusing the same agent API
- Medical pack: discovery and appointment requests only, hard refusal and escalation for diagnosis/treatment questions, PII redaction before provider calls, minimal retention, consent notice
- Compliance review gate before any medical tenant goes live

## Later (design seams only)

Public SaaS: billing, self-serve signup, template marketplace, white-label. All four sit on seams that already exist (`tenant.settings`, pack registry, branding config) and none of them requires touching the agent.

## What I need from you at each gate

1. Confirmation to start the next phase.
2. A test tenant with real data for the vertical in question (tourism data for P1/P2).
3. The production LLM provider choice (OpenAI or Gemini) with a key, so P1 evals run against the real target.
4. Any decision in `docs/03-decisions.md` you want reversed.

## Honest timeline

P0 is the only phase I would call close to a fixed scope. P1's quality depends entirely on how good the tourism catalog is, which is your data, not my code. P2's embedding decision needs a measurement pass I cannot do without your real queries. If a phase is slipping, the cause is nearly always data or keys, not the engine, and I will say so rather than widening the code.
