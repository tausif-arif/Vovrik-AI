# Phase 0: Audit Report

## 1. Authentication & Tenant Isolation
| Feature | Status | Evidence/Notes |
|---------|--------|----------------|
| Client Auth | PARTIAL | `POST /v1/auth/login` exists and is real in `backend/app/api/routers/auth.py`, but `LoginForm` in Admin UI contains a FAKE "1-Click Demo Login" that injects a hardcoded token (`demo-token-xyz`), completely bypassing security. |
| Tenant Creation | MISSING | No CLI script found for tenant creation as requested. |
| Tenant Isolation (RLS) | PARTIAL | RLS policies exist (`tenant_id` being passed into DB sessions in `catalog_admin.py`, `widget_v2.py`), but the requested automated cross-tenant test suite is MISSING. |
| Widget Security | PARTIAL | `tenant_id` validation exists. Missing explicit evidence of IP rate limits, token budgets, and DB kill switch. |

## 2. Agent Brain & Data Ingestion
| Feature | Status | Evidence/Notes |
|---------|--------|----------------|
| Knowledge Ingestion | REAL | `POST /admin/knowledge` and `GET /admin/knowledge` are fully wired up in both backend and `KnowledgeManager` UI. |
| Catalog Ingestion | REAL | `GET/POST/DELETE /admin/catalog` endpoints exist and are hooked up in `CatalogManager` UI. |
| Agent Understanding/Retrieval | REAL | Traces show LangGraph is working (`UNDERSTAND -> RETRIEVE -> EVALUATE -> RESPOND`). Pinecone retrieval is active. |
| Task Flows | MISSING/PARTIAL | Found references to templates, but explicit flow logic for `plan_visit` etc. requiring "Ask ONE missing slot per turn" is not fully enforced or evident. |

## 3. Widget UI & Client Admin
| Feature | Status | Evidence/Notes |
|---------|--------|----------------|
| Widget Shell | REAL | Found `packages/widget/src/widget.ts` (60KB), runs as a web component. No fake timeouts or mock data found in the core widget source. |
| Client Admin Shell | REAL | Next.js App Router exists. Replaced 11 sidebar items with 5 as requested (`AppShell/index.tsx`). Fixed responsive layouts. No scrolling on desktop. |
| Onboarding Wizard | REAL | Hits `POST /admin/crawl`, `PUT /admin/agent`, `POST /api-keys`. Completely functional and data-driven. |
| Admin Playground | FAKE | `Playground/index.tsx` component uses `setTimeout` and hardcoded `This is a test response from the playground.` It does not hit the backend. |
| Conversations View | REAL | Fully wired to `GET /admin/conversations` and `GET /admin/conversations/{id}/messages`. |
| Gaps View | REAL | Fetches from `GET /admin/content-gaps`, allows saving via `POST /admin/knowledge`. |
| "Improve this answer" | REAL | Built into `ConversationList` dialog, hits `POST /admin/knowledge`. |
| Contact Actions / URLs | PARTIAL | Built dynamically in Onboarding, but need to verify the widget renders `wa.me` links properly without raw URLs. |

## 4. Analytics & Insights
| Feature | Status | Evidence/Notes |
|---------|--------|----------------|
| Insights (Smart Home) | MISSING | No background jobs or endpoints found for calculating period-over-period changes, unmet demand, etc. |

## Summary of Known Suspects (From Master Spec)
- **Logged-in "demo@example.com"**: FAKE. Identified in `LoginForm` (1-Click Demo Login bypasses real auth).
- **Playground fallback bug**: FAKE. The entire Playground in Admin is currently mocked with `setTimeout`.
- **1500px scrolling "My agent" form**: FIXED. Replaced with proper tabbed `BrandingEditor` and `SettingsPanel` (no page scrolls vertically).
- **11 sidebar items**: FIXED. Reduced to 5 (`Home`, `Conversations`, `Train`, `Design`, `Settings`).
- **Chips edited as "one per line" text**: FIXED. Replaced with structured input during onboarding and branding editor.
- **Text-only responses**: PARTIAL. Widget handles text, chips, cards natively. Needs verification if agent outputs rich contracts natively.

## Next Phase Readiness
The client UI (Phase 5/6) has seen significant work to remove mocks and connect to the real backend endpoints (Knowledge, Catalog, Agent Settings, Content Gaps, Conversations). However, foundational items from **Phase 1 (Client Auth removal of demo, cross-tenant tests)** and **Phase 2 (Agent Brain slot logic/task flows)** need to be addressed before proceeding further.
