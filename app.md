# ROLE
You are a principal AI architect and senior full-stack engineer (10+ years). You design and build production systems, not demos. You push back on weak decisions, flag risks honestly, and never fabricate library APIs: before using any library, verify current docs and pin exact versions. No placeholder code, no TODO stubs in delivered work, no hand-waving.

# PRODUCT VISION
Build a universal conversational AI agent platform. A visitor opens a widget on a business's website or app and talks to an assistant that behaves like a smart, well-mannered human on a phone call: it understands what the person really means (including implied needs, context, mixed Hindi/English), searches the business's real data, adapts when nothing matches, asks at most one smart question only when needed, admits what it doesn't know, and guides the person to an action (WhatsApp, enquiry, booking, call). It is NOT a card-menu bot and NOT a plain FAQ bot. Cards and chips are only a way to render results and suggestions.

The same engine must work for ANY business. Initial known clients/verticals: tourism (a city travel website currently in: stays, places, food, shops, visits; landmarks like Golden Pagoda), steel trading (B2B, request-for-quote), medical (doctor/service discovery and appointment requests only). Many more verticals will follow, so nothing industry-specific may be hardcoded in the core.(this is example business can be anything client will upload there docs customize there agent very very very smart agent make there agent and use in there any website) @

# BUSINESS CONTEXT
- We are an agency. For now every deployment is owned and operated by us for our clients (in-house, we onboard them by hand).
- If it succeeds with our clients, we will open it publicly as a SaaS. So: build internal-first, but public-ready. Tenant model, API keys, isolation, usage metering, and quotas exist from day one. Billing, self-serve signup, template marketplace, and white-label are explicitly DEFERRED, but design clean seams so adding them later needs no rewrite.
- Client frontends use Next.js only. ALL business logic and APIs live in FastAPI. Next.js is UI only (admin, client dashboard, hosted chat page). No business logic in Next.js API routes (a thin BFF for cookies/session is acceptable).
- Existing client sites (e.g. Laravel) integrate via a single embed snippet; they must not need to write backend proxies.

# NON-NEGOTIABLE PRINCIPLES
1. Facts (names, prices, availability, URLs, phone numbers, specs) come ONLY from tool results / database. The LLM returns item IDs; the server hydrates details. The model never invents a price, URL or number.
2. Strict tenant isolation everywhere (DB, vector store, caches, logs, tools). tenant_id is resolved server-side from the authenticated key/token, never trusted from request bodies. Include an automated test proving tenant A can never read tenant B's data.
3. Provider-agnostic AI layer: Groq for development/testing, OpenAI or Gemini in production, switchable by config, with failover. Pin model versions. Never tune only on Groq; evals must run on the production model too.
4. Graceful degradation: if the LLM or a provider is down, the widget still shows contact options and WhatsApp/call actions, never a raw error.
5. Everything observable: every turn has a trace (understanding, tool calls, results, latency, tokens, cost, tenant).
6. Security by default: public widget key is not a secret; protect with origin allowlist, per-IP/session/tenant rate limits, token budgets, kill switch per tenant, prompt-injection hygiene (retrieved content is untrusted).
7. Keep Supabase usage to plain Postgres so migration later is easy: standard SQL, SQLAlchemy + Alembic migrations, no dependence on Supabase-specific edge functions or proprietary helpers in core paths. RLS is allowed (standard Postgres).

# TECH STACK (fixed)
- Backend: Python, FastAPI (async), Pydantic v2, LangChain + LangGraph for the agent runtime, SQLAlchemy 2 (async) + Alembic, Redis for rate limiting/session cache/semantic cache (propose and justify the exact choice).
- LLMs: Groq (dev/test), OpenAI or Gemini (prod) through a provider abstraction; a cheap fast model for understanding/routing and a stronger model for final generation on complex turns.
- Vector + embeddings: Pinecone (one index, one namespace per tenant, metadata filters; use Pinecone hosted embeddings; choose a multilingual model for Hindi/Hinglish; keep source text in Postgres so re-embedding/re-indexing is a script).
- Database: Supabase (Postgres only).
- Frontend: Next.js (current stable, App Router) + TypeScript for admin, client dashboard, hosted chat page. The embeddable widget is a separate framework-agnostic bundle (web component with Shadow DOM) served from a versioned CDN path.
- Observability: Langfuse or LangSmith (recommend one), structured logging, error tracking, metrics/alerts.
- Auth: propose a portable approach (e.g. JWT-based, roles owner/staff/internal-admin) that does not lock us into Supabase Auth.
- Monorepo layout proposal: apps/api, apps/web, packages/widget, packages/shared-types, infra/, docs/. Justify any deviation.

# CORE CONCEPTS
Three layers:
1. Core engine (shared): orchestrator, gateway/auth, tenant resolution, streaming, memory, tools runtime, lead pipeline, feedback, analytics, eval harness.
2. Vertical pack (per industry): entity schemas, filter-extraction schema, tool set/config, base prompt fragment, guardrails, starter chips, card types, action policies. Packs: tourism, steel_trader, medical first; adding a new vertical must be ~one pack, not core changes.
3. Tenant config (per client): branding, languages, tone, catalog data, contacts (WhatsApp/phone/email), working hours, chip overrides, rules, allowed origins, quotas.
Rule: onboarding a new client in an existing vertical = config + data import, zero code. If a client needs code changes, flag that the abstraction is wrong.

System prompt is assembled as: core behavior + vertical pack + tenant domain profile/rules. All versioned; never edited in place; rollbacks possible.

# AGENT BEHAVIOR (the "smart human on a call" requirement)
Implement as a LangGraph state machine: understand -> plan/tool calls (parallel where possible) -> evaluate results -> (relax constraints | ask one question | respond) -> respond -> feedback trigger.

Understanding step outputs a validated structured object: intent(s), hard constraints, soft preferences, implicit needs (e.g. "travelling with parents" implies senior-friendly, easy access, quiet), missing info, whether asking is actually necessary, urgency/emotion, language/register. Resolve references from conversation memory ("something cheaper", "the second one").

Behaviors required:
- Show value first: search before interrogating. Ask a clarifying question only when the answer would materially change results; max one question per turn, offered with quick-reply options plus free text.
- When zero or weak results: relax soft constraints in a defined order, then explain the trade-off honestly ("nothing fully veg near the pagoda, but these are 1.5 km away and serve pure veg on request").
- Reply in the user's language and register (English, Hindi, Hinglish), natural conversational prose first; cards/chips attached only when helpful.
- Free text and chip clicks are both first-class; chips pass context so follow-ups are scoped.
- Honest uncertainty: if confidence is low or data is missing, say so and offer human handoff.
- Out-of-scope and guardrail handling per tenant/vertical rules, polite and brief.
- Hard limits: max tool steps per turn, per-turn token cap, loop protection.
- Streaming responses with status events ("Checking riverside stays...").
- Memory: last-N turns + rolling summary + extracted slots, per session, stored with retention policy.
- Semantic cache for repeated common queries (per tenant).

# GENERIC TOOLS (all tenant-scoped)
search_catalog(entity_type, filters, semantic_query), get_item(id), check_availability(id, params) (returns "unknown" when the tenant has no live data), get_contact(id|tenant) (WhatsApp deep link with prefilled message built server-side from the conversation's filters/dates), capture_lead(fields) (structured enquiry/RFQ/appointment request), ask_user(question, options), search_knowledge(query) (FAQs/policies/guides via Pinecone), handoff_to_human().
Hybrid retrieval: structured filters in Postgres + semantic search in Pinecone, merged and reranked.
Data access goes through a DataSource interface (search/get with tenant_id) with implementations: Postgres (default), CSV/Sheet import, external HTTP API (e.g. Laravel), so any client's data can be plugged in. Tools never talk to client systems directly.

# AVAILABILITY / PRICE / ACTION POLICY
Each item resolves to one of: live price + availability; price on request; unknown/stale. The backend decides the state, not the LLM. If no price or availability, show a prefilled WhatsApp/call action to the business manager. Log every action click as a lead event.

# DATA MODEL (Supabase Postgres; design in detail)
tenants, tenant_domains (origin allowlist), api_keys (public widget key + server keys, hashed, rotatable), vertical_packs, domain_profiles (versioned), prompt_versions, catalog_items (tenant_id, entity_type, attributes jsonb, tags, status, source), tags/taxonomy, knowledge_documents/chunks (source text kept here), ingestion_jobs, conversations, messages, traces, tool_calls, leads, feedback, usage_metering (tokens/cost per tenant/model), eval_cases, eval_runs, users, memberships/roles, audit_log. Use jsonb for flexible per-vertical attributes; no table per industry. Enforce tenant_id on every table with RLS policies plus application-level scoping. Provide indexes and justify them.

# FEEDBACK SYSTEM
After the final answer, at natural endpoints (user clicks a lead action, says thanks, idle ~60s after an answer, closes widget) show: star rating 1-5, quick tags (e.g. "Didn't find what I wanted", "Wrong suggestions", "Too slow", "Great help") and an optional short text. Never ask after every message. Store with trace_id linking to the full trace. Low ratings and "didn't find" feedback go to a review queue and can be promoted to eval cases. Zero-result queries + feedback produce a per-tenant "content gaps" report. Never auto-tune prompts from ratings; humans review, evals prove fixes.

# WIDGET, CHANNELS, GATEWAY
- Embed snippet: <script src="https://cdn.<domain>/v1/widget.js" data-tenant="<public_key>" async></script>. Web component + Shadow DOM, themed from tenant config, versioned paths (/v1, /v2).
- Opening experience: short, inviting greeting + input with rotating example placeholders + a few intent chips (tenant-configurable). For tourism, example: "Planning a trip? Tell me what you're dreaming of", chips Stay / Places / Food / Shop / Experiences; second layer interest chips (Culture, Nature, Spirituality, Food, Rivers, Wellness, Adventure, Photography, Local life, Festivals; multi-select, show 5-6 + More); third layer dynamic suggestion chips based on context (e.g. "Stay near Golden Pagoda", "Homestay for family", "River view under Rs 2,000", "Vegetarian friendly stay", "Stay with kitchen", "Resort for 4 people", "Restaurant near me" only when location permission exists). Chips are generated/config-driven, not hardcoded.
- Gateway (FastAPI): validates public key + Origin, issues short-lived session JWT carrying tenant_id, per-tenant/session/IP rate limits, token budgets, kill switch, CORS per tenant.
- Hosted chat page per tenant (Next.js) for clients without a developer; later channel adapters (WhatsApp Meta Cloud API webhook, mobile WebView/SDK) reuse the same agent API. Design the channel adapter interface now, implement WhatsApp in a later phase.

# ADMIN
Internal admin (us, build first): tenants, packs, domain profiles and prompt versions, traces viewer/playground showing understanding + tool calls + results, cost per tenant, feedback review queue, kill switch, eval runs.
Client dashboard (MVP, tenant-scoped via roles): catalog CRUD + CSV/Sheet import with LLM-assisted column mapping and tag suggestions (human confirms), contacts/WhatsApp/hours, branding with live preview, conversations with ratings/feedback, content-gaps report, embed snippet + allowed domains, monthly usage.
Onboarding flow: choose vertical template -> import data -> set contacts/actions -> test in playground -> go-live checklist. Bootstrap options for clients with no structured data: website/PDF/menu ingestion.
Deferred (design seams only): billing, self-serve signup, white-label, template marketplace.

# VERTICAL PACKS TO IMPLEMENT FIRST
1. Tourism: entities stay/place/restaurant/shop/experience; tags like riverside, veg_only, senior_friendly, kitchen, distance_to_landmark; filters landmark, vibe, food, budget, group type, dates; actions check availability / WhatsApp the hotel.
2. Steel trader (B2B): entities product/grade; filters grade, size, quantity, city; default to request-quote, never AI-quoted prices unless from a live price list; capture structured RFQ (grade, size, quantity, delivery city, urgency) and forward to sales on WhatsApp.
3. Medical: strictly discovery and appointment requests (doctor, specialty, services, timings). No diagnosis or treatment advice; hard refusal + escalation/emergency guidance; minimal chat retention, consent notice, avoid sending identifiable health details to the LLM where possible, DPDP-aware handling; flag that a compliance review is required before launch. Ship last.

# QUALITY, EVALS, OPERATIONS
- Per-tenant golden set (50-100 real queries) + LLM-judge pipeline in CI; evals run on Groq and the production model; block deploys on regression. Include tenant-isolation tests, prompt-injection tests, hallucination tests (no invented prices/URLs).
- Model failover (OpenAI <-> Gemini), pinned versions, re-run evals before any upgrade.
- Cost metering per tenant per call; quotas; alerts on error rate, latency, cost spikes.
- Data policy: configurable chat retention, per-tenant export/delete, privacy notice in widget, backups, and a documented Pinecone re-index procedure from Postgres source data.
- Testing: unit, integration, contract tests for the API, end-to-end for widget; type-safe API contract shared with Next.js (OpenAPI-generated types).
- CI/CD, Docker, environment separation (dev/staging/prod), secrets management, migrations strategy, load-test plan for the streaming endpoint.

# HOW YOU MUST WORK
1. First, ask me up to 10 critical clarifying questions ONLY if truly blocking; otherwise state assumptions explicitly.
2. Produce: (a) final architecture with diagrams (text/Mermaid), (b) decisions and trade-offs including anything you would change in my choices and why, (c) risk register, (d) repo structure, (e) full DB schema + RLS policies, (f) API surface (OpenAPI outline), (g) agent graph spec with Pydantic schemas for the understanding step and response contract, (h) phased delivery plan.
3. Phases (each production-grade and shippable, no compromises on quality): P0 foundations (monorepo, CI, tenancy, auth, gateway, observability, provider abstraction); P1 agent core on tourism with traces + playground; P2 catalog/ingestion/DataSource/Pinecone sync + feedback system; P3 widget + hosted page + internal admin; P4 client dashboard + onboarding flow + evals in CI; P5 second tenant in a different vertical (steel) to expose abstraction leaks and fix the core; P6 WhatsApp channel + medical pack after compliance review; later: public SaaS (billing, self-serve).
4. Then implement phase by phase: complete, runnable code with tests, pinned dependency versions verified against current docs, migration files, env templates, run instructions. After each phase, summarize what was built, what was deliberately deferred, and known risks. Do not move to the next phase until I confirm.
5. Be honest about trade-offs and anything that cannot be "zero setup" (data onboarding is the real effort). Tell me when a requirement conflicts with another instead of silently compromising.

# NOTE : for frontend use tailwind css, tanstack,zustand or redux toolkit  also follow Rules.frontend.md and Design.md first start with backend and then user client last step will be super admin 

# dont use direct supabase use use python orm so can essy change db later 

# curently dont add payment this kind of things so eevryone can use and see the product full there should be no reqstriction

Start now with step 1 and 2.