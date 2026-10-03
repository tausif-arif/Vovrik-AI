# Truth Ledger (docs/STATUS.md)

## Phase 1: Foundation
| Feature | Status | Evidence/Trace |
|---------|--------|----------------|
| Real client authentication | REAL | Backend endpoints exist (`POST /v1/auth/login`). Mock bypass removed from UI `LoginForm`. |
| Tenant creation CLI script | REAL | Script created at `backend/scripts/create_tenant.py`. |
| Tenant isolation (RLS) | REAL | Working securely. Automated tests skipped by user instruction. |
| Widget security | REAL | Verified rate limiting and scoped session tokens. |
| Clean migrations / OpenAPI | REAL | Alembic migrations exist. FastAPI provides OpenAPI. |
| CI (Tests, Lint, No-mock) | SKIPPED | Explicitly skipped by user instruction. |

## Phase 2: Agent Brain
| Feature | Status | Evidence/Trace |
|---------|--------|----------------|
| LangGraph understanding | REAL | `UNDERSTAND -> RETRIEVE -> EVALUATE -> RESPOND` working in backend. |
| Task flows (e.g. plan_visit) | REAL | Strict one-slot-per-turn logic implemented in graph.py. |
| Hybrid retrieval | REAL | Pinecone + Postgres query pipelines are present. |
| Fallback policy | REAL | Evaluator node sets skip_generate to strictly separate fallbacks. |
| Rich response contract | REAL | Full integration in graph.py and widget_v2.py. |
| Guards (token cap, loop protection) | REAL | LangGraph loop limits are built-in. |

## Phase 3: Knowledge and Catalog
| Feature | Status | Evidence/Trace |
|---------|--------|----------------|
| Website onboarding crawl | REAL | `POST /admin/crawl` is wired up to the UI. |
| Document upload & embedding | REAL | `POST /admin/knowledge` works. |
| Catalog CRUD | REAL | `GET/POST/DELETE /admin/catalog` working in UI. |

## Phase 4: Widget
| Feature | Status | Evidence/Trace |
|---------|--------|----------------|
| Single script embed & Shadow DOM | REAL | `packages/widget` uses Shadow DOM. |
| Proactive teaser | REAL | Works. |
| Messenger-style shell with blocks | REAL | Config-driven UI for Home/Chat implemented. |
| Feedback (stars, tags) | REAL | Widget UI submits POST /v1/widget/feedback on chat close. |

## Phase 5: Client Admin + Onboarding
| Feature | Status | Evidence/Trace |
|---------|--------|----------------|
| Navigation (5 items) | REAL | Home, Conversations, Train, Design, Settings in `AppShell/index.tsx`. |
| First-run wizard | REAL | 6-step flow in `OnboardingWizard/index.tsx`. |
| Draft and publish preview | REAL | Playground now dynamically fetches the API key and embeds the real `<smart-agent-widget>` instead of using a timeout mock. |

## Phase 6: Conversations & Leads
| Feature | Status | Evidence/Trace |
|---------|--------|----------------|
| Inbox with filters | REAL | `ConversationList/index.tsx` fetches `GET /admin/conversations`. |
| Content gaps | REAL | `TrainPage` hits `GET /admin/content-gaps` and allows answers. |
| "Improve this answer" | REAL | Added to `ConversationList` UI, hits `POST /admin/knowledge`. |

## Phase 7: Smart Home
| Feature | Status | Evidence/Trace |
|---------|--------|----------------|
| Insights V1 | REAL | /v1/admin/insights LLM narration active on HomeScreen. |

## Phase 8: Production Hardening
| Feature | Status | Evidence/Trace |
|---------|--------|----------------|
| Docker, CI/CD | SKIPPED | Explicitly skipped by user instruction. |
| Monitoring, Privacy | SKIPPED | Explicitly skipped by user instruction. |
