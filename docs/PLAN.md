# Revised Delivery Plan

## Accelerated Phases (Shrink due to existing work)
1. **Phase 3 (Knowledge & Catalog):** Both knowledge document ingestion (`POST /admin/knowledge`) and Catalog item creation (`POST /admin/catalog`) are fully wired up in the frontend UI (`KnowledgeManager` and `CatalogManager`) to the real backend endpoints. The website crawler endpoint (`POST /admin/crawl`) is also functional. This phase shrinks drastically.
2. **Phase 5 & 6 (Client Admin, Onboarding, Conversations, Gaps):** The `AppShell` was reduced to the requested 5 tabs without scrolling. The `ConversationList` fetches real data and allows "Improve this answer" saving directly to the DB. The `OnboardingWizard` sends real payloads. The UI foundation is 80-90% done.
3. **Phase 4 (Widget):** The widget is rendering as a Shadow DOM web component without fake timeouts. It fetches real data from the backend.

## Expanded / Blocked Phases (Where most work remains)
1. **Phase 1 (Foundation):** We must rip out the `1-Click Demo Login` bypass in `LoginForm` and wire it up to real JWT session handling. A CLI script for tenant creation needs to be written. The automated cross-tenant tests must be added.
2. **Phase 2 (Agent Brain):** The strict logic of task flows (e.g. `plan_visit`) requiring exactly one missing slot to be asked per turn needs to be implemented. The fallback logic enforcement (never in the same turn as another answer) needs unit tests to guarantee compliance.
3. **Phase 7 (Smart Home/Insights V1):** Completely untouched. Requires building scheduled cron jobs or analytics endpoints in FastAPI to generate period-over-period metrics without letting the LLM compute raw numbers.
4. **Phase 8 (Production Hardening):** No CI/CD, Dockerization, or load testing has been established yet.

## Risks
1. **Fake Playground:** The `Playground` in the Client Admin is currently totally mocked with `setTimeout`. Re-wiring it to the real agent API (`/v1/chat`) requires ensuring it passes the right draft configurations instead of published ones.
2. **Contact Actions:** The onboarding wizard allows defining WhatsApp URLs dynamically, but we need to ensure the widget is robustly interpreting these without falling victim to XSS or malformed payloads.

## Questions for you
1. **Tenant Creation:** Should the CLI script for tenant creation be written in Python inside `backend/scripts/`?
2. **Insights Generation:** For Phase 7, how often should the scheduled jobs run, and do you have a preference on the queuing system (e.g., Celery, arq, or just FastAPI `BackgroundTasks`)?
3. **Playground Backend Endpoint:** Should the Playground hit the standard public `/v1/chat` endpoint by passing a specific "draft" header, or should we expose an authenticated `/admin/chat-preview` endpoint?
