# MASTER SPEC: AI GUIDE PLATFORM (PRODUCTION BUILD)

## 0. READ THIS FIRST
This is NOT a demo, a prototype, a school project or a test app. It is a product that real businesses will put on their live websites and real customers will talk to. The current build looks like a test app: static content, placeholder text, fake or mocked behavior, a confusing admin and a basic UI. Your job is to find everything fake, replace it with the real thing, and deliver a product that can go live.
You are acting as a principal AI architect plus a senior full-stack engineer with product-design taste. You push back on weak decisions. You never fabricate. If a requirement is unclear or something blocks you, ask me; do not invent a design, a feature or an API.

## 1. PRODUCT DEFINITION
A business pastes one script tag on its website. Visitors see a proactive AI guide that greets them first and then leads the conversation like a warm, competent person on a phone call: it understands what they mean (English, Hindi, Hinglish), searches the business's REAL data, adapts when nothing matches, asks at most one question at a time, answers with rich UI (chips, steppers, date pickers, cards, itineraries, contact buttons), and moves them to an action (WhatsApp, call, enquiry, appointment request). It identifies itself as an AI assistant and offers a human option at all times.
The business owner uses a client admin to onboard in minutes (starting from their website URL), previews the REAL agent, trains it by fixing gaps, sees conversations, leads and feedback, and gets smart, evidence-based suggestions.
It must work for ANY domain (tourism, medical appointments, steel trading, anything) through configuration, vertical templates and data. Nothing domain-specific is hardcoded in code.

## 2. SCOPE
IN: backend (FastAPI), widget, client admin (Next.js), onboarding, knowledge and catalog ingestion, agent, conversations, leads, feedback, content gaps, usage, insights v1, production hardening.
OUT for now (do not build, do not stub, do not mock): super admin UI (tenants are created by CLI script and invite link), billing, white-label control plane, WhatsApp Cloud API channel, business-data connectors and deep BI dashboards. Keep the architecture ready (tenant_id everywhere, config via env, no hardcoded hosts) but build none of it.

## 3. NON-NEGOTIABLE RULES (ANTI-FAKE)
1. No static or fake data in any production code path: no hardcoded arrays used as data, no lorem ipsum, no placeholder copy shown to users, no Math.random data, no setTimeout-simulated loading or typing, no mocked fetch, no demo users (e.g. demo@example.com), no buttons without working handlers, no forms that do not persist.
2. Every agent reply is generated per turn by a real LLM from the user's message, conversation memory and real tool results. No keyword if/else bot logic, no canned answer tables, no hardcoded itineraries or responses.
3. Facts (names, prices, timings, numbers, URLs) come only from the database or vector store via tools. The LLM returns item IDs; the server hydrates the details. The model never invents a fact.
4. The preview in the admin runs the real widget against the real backend using the draft configuration. It is never a static mock.
5. Sample data is allowed only in a seed script, flagged is_sample, shown with a visible "Sample data" label in the admin, and removable in one click. Never in production code paths.
6. Strict tenant isolation (DB with RLS, Pinecone namespaces, caches, logs, storage) with automated tests.
7. Never claim something works until you have run it and shown the output.
8. Do not add features that are not in this spec. Do not remove working functionality without telling me why.

## 4. WORKING METHOD
- Truth ledger: maintain docs/STATUS.md listing every feature as REAL, PARTIAL or MISSING with an evidence link (test name, command output, trace ID or screenshot). A feature may be marked REAL only with a passing automated test or a recorded real run.
- Automated no-mock check in CI: fail the build if forbidden patterns (lorem ipsum, placeholder strings, hardcoded sample data arrays, simulated delays, demo credentials) appear outside seed/test directories.
- Each phase: (1) write a short plan listing the files you will touch, (2) implement, (3) run everything, (4) paste evidence for every acceptance test, (5) self-audit against section 3, (6) update docs/STATUS.md, (7) STOP and wait for my approval. Do not start the next phase on your own.
- Preserve what already works: keep working APIs and schemas, migrate safely, never rewrite wholesale without justification.
- Stack: FastAPI (async) + Pydantic v2, LangChain/LangGraph, SQLAlchemy 2 + Alembic on Supabase Postgres (plain Postgres only), Pinecone (one namespace per tenant, hosted multilingual embeddings), Redis, S3-compatible storage, Groq for dev and OpenAI or Gemini for production behind a provider abstraction with failover, Next.js (App Router) + TypeScript for the client admin, widget as a framework-agnostic web component with Shadow DOM. Verify every library API against current docs and pin versions.
- Evidence format: command + real output, conversation transcripts, and screenshots at 1440x900, 768x1024 and 390x844.

## 5. DESIGN RULES (WIDGET AND ADMIN)
- Clean, modern, FLAT. NO gradients anywhere, no glassmorphism, no neon, no decorative blobs, no stock AI-chat look.
- Neutral palette (white, soft gray surfaces, near-black text) plus ONE accent color taken from the tenant's brand. Consistent 4/8-based spacing scale, a defined type scale (one font family, 2 weights), 12 to 16 px radii, 1 px subtle borders, minimal soft shadows only for floating layers.
- Real component system: Tailwind + shadcn/ui (Radix primitives), TanStack Query, TanStack Table, React Hook Form + Zod. You may propose alternatives with justification.
- Responsive for real: widget works from 320 px up (full-height sheet on mobile with safe-area insets); admin works on mobile (bottom nav, stacked panels), tablet and desktop. On desktop (1280x720 and 1440x900) no page scrolls vertically: fixed-height shell, only lists and panels scroll internally.
- Every state is designed: loading skeletons, empty states with a clear next action, errors with recovery, success feedback, disabled states.
- Accessibility: keyboard navigation, focus management, aria-live for streaming messages, WCAG AA contrast, reduced-motion support.
- No developer jargon in client-facing UI (no "traces", "namespace", "retrieval", "embedding").

## PHASE 0: AUDIT (no feature work)
Run the whole app. For every screen, button, endpoint and agent behavior classify REAL / PARTIAL / FAKE / MISSING with evidence (file paths, trace IDs, screenshots).
Hunt for: hardcoded or static content, placeholder text, simulated delays, mocked or static JSON responses, demo auth, buttons or forms that do nothing or do not persist, a preview that does not call the backend, hardcoded chips/greetings/tenant text in the widget, hardcoded model names or keys, unauthenticated endpoints, queries missing tenant_id, missing migrations, missing error handling.
Known suspects from my screenshots (verify each): a logged-in "demo@example.com" user; chips edited as "one per line" text; contact actions entered as raw wa.me URLs; the playground fallback bug where "I couldn't answer that" appears for the reply "4days" and together with another message; text-only responses; a 1500px+ scrolling "My agent" form; 11 sidebar items.
Verify the agent: the trace shows a real provider, model and tokens per turn; retrieval really queries Pinecone and Postgres; tools really run; context really reaches the understanding step.
Deliver: docs/AUDIT.md (table of findings), docs/STATUS.md (truth ledger), a revised plan stating which phases shrink because work already exists, risks, and questions for me. No code changes besides tooling needed to audit. STOP.

## PHASE 1: FOUNDATION (backend + admin shell)
- Real client authentication (email + password with secure hashing, or magic link; sessions/JWT with refresh; password reset by email; roles owner and staff). Remove all demo auth.
- Tenant creation by CLI script and invite link (no super admin UI). Tenant settings stored in DB.
- Tenant isolation everywhere (RLS + application scoping) with an automated cross-tenant test suite.
- Widget security: public tenant key, Origin allowlist from tenant domains, short-lived session tokens, rate limits per IP/session/tenant, token budgets, a DB kill switch.
- Clean Alembic migrations, env-based config, secrets handling, structured logging, global error handling, health and readiness endpoints, OpenAPI contract with a generated TypeScript client.
- CI: lint, types, unit and integration tests, the no-mock check.
Tests: F1 login/logout/reset works for real users; F2 tenant A cannot read tenant B anywhere (automated); F3 widget request from a non-allowlisted Origin is rejected; F4 rate limit and kill switch work; F5 CI fails when a forbidden mock pattern is introduced. STOP.

## PHASE 2: AGENT BRAIN
- Understanding step on every turn receives recent history, the last question asked and slot state. Short replies ("4days", "4 din", "yes", "cheaper", "the second one") are resolved against the last question. Retrieval queries are rewritten using context. Replies match the user's language (English/Hindi/Hinglish).
- Task flows defined in vertical templates and tenant config (not code): tourism plan_visit (slots days, interests, optional group, dates, budget), find_stay, plus book_appointment and request_quote templates. Ask ONE missing slot per turn only when needed; accept several slots in one message; produce results as soon as required slots are filled; ask optional slots afterwards as refinement chips.
- Hybrid retrieval (Postgres filters + Pinecone semantic) with constraint relaxation and honest trade-off explanations.
- Fallback policy: "I couldn't answer that" only when no grounded answer exists after retrieval and relaxation; never in the same turn as another answer; never for slot answers; always with the tenant's contact actions.
- Rich response contract validated with Pydantic and rendered natively by the widget: text, chips (single/multi), stepper, date_range, cards (max 3, hydrated), itinerary (days > time-of-day > items with a one-line reason), summary_confirm, contact_actions. Refinements modify the existing result instead of restarting.
- Guards: max tool steps per turn, token cap per turn, loop protection, prompt-injection hygiene (retrieved text is untrusted), PII-minimizing logging.
- Provider abstraction with failover and pinned model versions; evaluation harness running scripted conversations against the real provider with latency and cost reported.
Tests: A1 "Plan my visit" asks exactly ONE question with chips; A2 replying "4days" fills days=4, no fallback; A3 "Nature aur culture, 4 din" fills both slots and returns an itinerary; A4 "make it more relaxed" adjusts the existing itinerary; A5 interest with no data gives an honest answer, alternatives and contact actions; A6 automated test: fallback and generated text never appear in the same turn; A7 every itinerary item ID exists in the DB; A8 injection text in a knowledge document is ignored; A9 LLM provider failure produces a graceful fallback with contact actions; A10 first token latency and per-turn cost reported. STOP.

## PHASE 3: KNOWLEDGE AND CATALOG (REAL INGESTION)
- Website onboarding crawl: from a URL extract pages, logo, brand colors, contact details, FAQs, offerings; LLM-assisted proposals of business summary, catalog candidates and FAQs that the owner reviews, never auto-published.
- Document upload (PDF, DOCX, TXT, CSV, XLSX, MD) to S3-compatible storage; async worker with job status (uploaded, parsing, chunked, embedded, failed) and retry; chunking, embeddings to the tenant namespace with metadata (document_id, source, type, language); replace and delete per document; reindex script from Postgres source text.
- Catalog: items with flexible attributes (jsonb), tags, status, images, price or "price on request", optional availability; CRUD, CSV/Sheet import with column mapping assisted by the LLM and confirmed by a human, bulk actions; Postgres and Pinecone always in sync.
Tests: K1 crawl of the Namsai site yields reviewable proposals; K2 upload a 40-page PDF, status progresses, agent answers from it; K3 replacing a document removes stale vectors; K4 catalog import with mapping works; K5 deleting an item removes it from retrieval; K6 reindex reproduces the index from Postgres. STOP.

## PHASE 4: WIDGET
- Single script tag + public key embed, versioned CDN path, Shadow DOM, themed from tenant config (accent color, logo/avatar, name, greeting, language).
- Proactive, page-aware teaser (once per session; ~6 s, 40% scroll or exit intent; dismissible) generated for the page context.
- Messenger-style shell with tabs Home | Chat (history) | optional Explore, enabled per tenant. Home is an ordered list of config-driven blocks rendered by one generic renderer: hero (greeting + avatar + "AI assistant"), ask_anything, resume_conversation, announcement (with start/end dates), info_status (hours, typical reply time), quick_actions (start a task flow), featured_items (query-driven from the catalog), link_cards, faq_list (from knowledge), contact_actions (built from number + message template). Blocks support ordering, enable/disable, scheduling, page-aware visibility and click analytics. Adding a block type needs only a schema, a renderer and a registry entry.
- Chat: streaming with honest status events, native rendering of every rich block type, stop button, 1000-character limit, human handoff in the menu, start over.
- Feedback: appears after an action click, a thank-you, idle time after an answer or on close after a real conversation, never after every message; 1 to 5 stars, quick tags, optional text, linked to the trace.
- Cached last-known config when offline; graceful fallback when the backend or LLM is down (contact actions, never fake content). Responsive from 320 px; mobile full-height sheet.
Tests: W1 changing config changes the widget with no redeploy; W2 a tourism tenant and a clinic tenant render different homes from the same bundle; W3 a scheduled announcement disappears after its end date; W4 featured_items follows catalog changes; W5 quick action opens chat directly in its task flow; W6 contact_actions produces a valid wa.me link from number + template; W7 feedback is stored with trace_id; W8 accessibility audit; W9 screenshots at the three viewport sizes. STOP.

## PHASE 5: CLIENT ADMIN + ONBOARDING + REAL PREVIEW
Navigation (5 items): Home | Conversations | Train | Design | Settings. (Leads, feedback and conversations merge into Conversations; knowledge, catalog and content gaps merge into Train; look, greeting, home blocks and chips go to Design; contacts, domains, team and usage go to Settings.)
First-run wizard, one screen per step with progress and skip: (1) enter the website URL and crawl; (2) review what we found (accept, edit or remove cards); (3) contacts as phone number + message template, system builds the links (clients never paste raw URLs); (4) look and first message (logo, accent color, assistant name, greeting, AI-suggested chips with drag to reorder); (5) test with 5 AI-suggested questions in the real preview; (6) publish and go live (snippet and domain verification).
Draft and publish: edits go to a draft configuration; the preview runs the REAL widget against the REAL backend with the draft; "Publish" promotes it with versioning and one-click rollback. Test conversations from the preview are flagged and excluded from analytics.
Design screen: split view with controls on the left and the live preview on the right; clicking an element in the preview selects its control; a block editor for the widget home (add, reorder, toggle, schedule); "Suggest with AI" for greetings, chips and descriptions.
Speed: inline editing, autosave with undo, bulk actions, Cmd+K command palette, optimistic updates. The playground opens as a slide-over from any page.
Tests: C1 URL to live agent in under 10 minutes on the Namsai site; C2 add a catalog item in 3 clicks or fewer; C3 change the greeting and see the preview update live with no save button; C4 no vertical page scroll at 1440x900 and 1280x720; C5 draft changes do not affect the live widget until published, and rollback works; C6 preview answers use real retrieval (trace linked); C7 a first-time user can find where to change the WhatsApp number without help; C8 the admin is fully usable at 390x844. STOP.

## PHASE 6: CONVERSATIONS, LEADS, FEEDBACK, GAPS
- Conversations inbox with filters (leads, low-rated, unanswered, date), full transcript, rating, tags and the actions the visitor took.
- Leads: every action click and enquiry stored with context (what the visitor wanted, constraints, dates); status handling; export.
- Content gaps: questions the agent could not answer, grouped by topic, each with an inline "Add answer" that saves to knowledge and a "Re-test now" button.
- "Improve this answer" on any message: side panel to add the missing fact or choose a source, save, instantly re-run the question.
- Usage and limits visible to the client in plain language.
Tests: G1 a zero-result question appears in Gaps; G2 add answer then re-test: the agent now answers from it; G3 low-rated filter opens the right conversation; G4 a lead created from a WhatsApp click contains the conversation context; G5 export works. STOP.

## PHASE 7: SMART HOME (INSIGHTS V1, AGENT DATA ONLY)
Scheduled jobs compute deterministic findings from the tenant's own conversation data: period-over-period changes, trending topics and intents, unmet demand, drop-off points, response quality trends. The LLM only narrates and prioritizes computed findings; it never computes numbers. Each insight shows evidence (the underlying numbers and a link to example conversations), a confidence level, a minimum sample size guard, and a suggested action (for example "Add ground-floor rooms: 40 questions last month found none"). "Needs attention" on Home lists the actions. Batch generation with caching to control LLM cost. Optional weekly email digest.
Tests: I1 every insight's numbers reproduce from a SQL check; I2 no insight is produced below the minimum sample size; I3 a suggested action links to the exact gap or conversations; I4 LLM cost per tenant per week is reported. STOP.

## PHASE 8: PRODUCTION HARDENING AND GO-LIVE(ignore this now)
- Docker images, environment separation (dev, staging, prod), CI/CD deployment, TLS and custom domains, secrets management, no hardcoded hosts or tenants so a dedicated instance can be stood up from the same images (document the procedure).
- Monitoring and alerting (errors, latency, provider failures, cost spikes), error tracking, observability traces, backup and restore test, load test of the streaming endpoint with results reported.
- Security review: OWASP checks, prompt-injection tests, key handling, dependency audit, CORS, CSP for the widget.
- Privacy: configurable chat retention, per-tenant export and delete, consent/privacy notice text in the widget.
- Documentation: owner guide (onboarding, training, reading conversations), embed guide for developers (Laravel, WordPress, Next.js, plain HTML), operations runbook.
Tests: P1 staging deploy from a clean machine using the README only; P2 restore from backup verified; P3 load test numbers at stated concurrency; P4 security checklist results; P5 retention and delete verified; P6 the embed guide works on a plain HTML page and a Laravel Blade page.

## FINAL ACCEPTANCE (the product is done when this passes end to end, live, with real data)
1. A new business owner receives an invite, signs in, enters their website URL, reviews the proposals, sets contacts, previews the real agent, publishes, and pastes the snippet, all in under 10 minutes.
2. A visitor on the live page sees the proactive greeting, taps "Plan my visit", answers ONE question at a time with chips and steppers, and gets a real itinerary from the business's data, then contacts the business on WhatsApp with a prefilled message.
3. The owner sees that conversation and lead, rates and fixes a weak answer through "Improve this answer", re-tests it successfully, and sees an evidence-based insight on Home.
4. docs/STATUS.md shows every feature REAL with evidence, and the CI no-mock check passes.

## WHEN BLOCKED
Stop and ask me. Report what you tried and what you need. Never fill gaps with invented content, fake data or guessed APIs.

Start with PHASE 0 now.