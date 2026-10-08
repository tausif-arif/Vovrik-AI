# Backend Architecture Specification: Feature-First & AI Machinery

This document defines the official production folder structure and architectural standard for the `smart-agent` backend.

All code must strictly follow this structure so any engineer can understand what each file does from Day 1.

---

## High-Level Architecture Overview

The backend is strictly divided into three distinct layers:

```
backend/app/
├── core/         Platform Foundation (Database session, Config, Errors, Security, Middleware)
├── features/     Product & Business Capabilities (Tenants, Auth, Chat, Catalog, Knowledge, Leads)
├── ai/           AI Machinery (LLMs, Vector Stores, Embeddings, LangGraph, Tools, Guardrails)
└── main.py       FastAPI entry point (mounts feature routers & lifespans)
```

---

## 1. `features/` — Product & Business Capabilities

Every business domain is completely encapsulated in its own directory using the **5-File Standard**:
- `routes.py`: FastAPI endpoints (HTTP methods, parameters, status codes).
- `service.py`: Business logic and orchestration (calls repositories and the AI engine).
- `repository.py`: Pure database queries (SQLAlchemy selects, filters, inserts, updates).
- `schemas.py`: Pydantic request & response validation models.
- `models.py`: SQLAlchemy ORM database table definitions.

```
features/
│
├── auth/                         # User Authentication & Security
│   ├── routes.py                 # /v1/auth/login, /logout, /refresh, /me, /reset-password
│   ├── service.py                # Password hashing, JWT issuance, token rotation
│   ├── repository.py             # User, Membership, PasswordResetRequest DB queries
│   ├── schemas.py                # LoginRequest, TokenResponse, UserResponse
│   └── models.py                 # User, Membership, PasswordResetRequest tables
│
├── tenants/                      # Client Businesses & API Keys
│   ├── routes.py                 # /v1/admin/tenants, /api-keys, /onboarding/activate
│   ├── service.py                # Tenant onboarding, domain validation, API key hashing
│   ├── repository.py             # Tenant, TenantDomain, ApiKey DB queries
│   ├── schemas.py                # TenantCreate, ApiKeyCreate, CreatedKeyResponse
│   └── models.py                 # Tenant, TenantDomain, ApiKey, RefreshToken tables
│
├── catalog/                      # Business Data Items (Stays, Tours, Activities, Products)
│   ├── routes.py                 # /v1/catalog (search), /v1/admin/catalog/*, /import/csv
│   ├── service.py                # Catalog filtering, spreadsheet auto-mapping, ingestion jobs
│   ├── repository.py             # CatalogItem, Tag, IngestionJob DB queries
│   ├── schemas.py                # CatalogItemResponse, ColumnMapping, ImportPreview
│   └── models.py                 # CatalogItem, Tag, CatalogItemTag, IngestionJob tables
│
├── knowledge/                    # Client Knowledge Base & Web Scraper
│   ├── routes.py                 # /v1/admin/knowledge, /knowledge/chunks, /crawl, /upload
│   ├── service.py                # PDF extraction, web crawler, chunking & sync orchestrator
│   ├── repository.py             # KnowledgeDocument, KnowledgeChunk DB queries
│   ├── schemas.py                # DocumentUploadResponse, CrawlRequest, ChunkResponse
│   └── models.py                 # KnowledgeDocument, KnowledgeChunk, VectorIndexState tables
│
├── chat/                         # Public Visitor Widget Chat & Sessions
│   ├── routes.py                 # /v1/widget/session, /config, /teaser, /stream (SSE turns)
│   ├── service.py                # Visitor session handling, stream orchestrator (invokes ai/)
│   ├── repository.py             # Conversation, Message DB queries
│   ├── schemas.py                # WidgetSessionRequest, WidgetConfigResponse, TurnRequest
│   └── models.py                 # Conversation, Message tables
│
├── leads/                        # Lead Capture & Enquiries
│   ├── routes.py                 # /v1/widget/lead, /v1/admin/leads, /v1/admin/leads/export
│   ├── service.py                # Lead extraction, deduplication, CSV export generator
│   ├── repository.py             # Lead, LeadEvent DB queries
│   ├── schemas.py                # LeadCreateRequest, LeadResponse, LeadExportFilter
│   └── models.py                 # Lead, LeadEvent tables
│
├── analytics/                    # Admin Dashboard Stats, Tracing & Feedback
│   ├── routes.py                 # /v1/admin/overview, /insights, /usage, /traces, /feedback
│   ├── service.py                # Metrics aggregation, Langfuse trace logging, content gaps
│   ├── repository.py             # Feedback, Trace, ToolCall, UsageRecord, ContentGap queries
│   ├── schemas.py                # OverviewStatsResponse, UsageResponse, FeedbackSubmitRequest
│   └── models.py                 # Feedback, Trace, ToolCall, UsageRecord, ContentGap tables
│
└── integrations/                 # External Channels & Services
    ├── routes.py                 # /v1/integrations/whatsapp, /webhooks
    ├── service.py                # WhatsApp link generators, webhook dispatchers
    ├── repository.py             # Integration credential queries
    ├── schemas.py                # WebhookPayload, WhatsAppConfig
    └── models.py                 # IntegrationConfig table (if needed)
```

---

## 2. `ai/` — AI Machinery (Pure Intelligence Engine)

The AI layer is completely decoupled from HTTP requests and database sessions. It accepts typed python objects and returns structured outputs or streams.

```
ai/
│
├── llm/                          # Provider Abstraction
│   ├── base.py                   # BaseLLMClient interface (invoke, astream)
│   ├── groq.py                   # Groq provider (Llama-3, etc.)
│   ├── openai.py                 # OpenAI provider (GPT-4o, etc.)
│   ├── gemini.py                 # Gemini provider
│   └── factory.py                # Dynamic LLM client factory based on env/tenant
│
├── embeddings/                   # Text to Vector Embeddings
│   ├── base.py                   # BaseEmbeddingClient interface
│   └── provider.py               # FastEmbed / Hosted / OpenAI embedding client
│
├── vectorstore/                  # Vector Database Abstraction
│   ├── base.py                   # BaseVectorStore interface (upsert, query, delete)
│   └── pinecone.py               # Pinecone tenant namespace manager
│
├── retrieval/                    # Hybrid Search Engine
│   └── service.py                # Merges keyword search (Postgres) + semantic vector search (Pinecone)
│
├── graph/                        # LangGraph Conversational State Machine
│   ├── state.py                  # AgentState (memory, slots, intent, tool results)
│   ├── nodes.py                  # State machine nodes (understand, retrieve, evaluate, respond)
│   └── graph.py                  # Compiled LangGraph DAG with conditional edges
│
├── tools/                        # Agent Tools (Callable by the LLM)
│   ├── base.py                   # BaseTool definition
│   ├── registry.py               # Tool registry & tenant tool scoping
│   ├── search_catalog.py         # Search business catalog items
│   ├── search_knowledge.py       # Search FAQ & knowledge chunks
│   ├── get_contact.py            # WhatsApp & phone handoff link builder
│   └── check_availability.py     # Real-time availability check
│
├── guardrails/                   # Safety, Anti-Hallucination & Policy Layer
│   ├── base.py                   # Guardrail interface (validate_input, validate_output)
│   ├── input_guards.py           # Prompt injection detection, jailbreak filter, length limits
│   ├── output_guards.py          # Hallucination check, fake price blocker, schema conformance
│   └── domain_policies.py        # Vertical domain rules (Tourism vs Medical vs Steel)
│
└── prompts/                      # Prompts Vault & Industry Packs
    ├── system.py                 # Base assistant persona & instructions
    ├── templates.py              # Dynamic few-shot examples & slot extraction templates
    └── vertical_packs.py         # Industry definitions (chips, greetings, constraints)
```

---

## 3. `core/` — Platform Foundation

Shared infrastructure required across the application. No business domain logic lives here.

```
core/
├── config.py                     # Pydantic Settings & environment variables
├── errors.py                     # Standard Problem+JSON AppError hierarchy
├── logging.py                    # Structured JSON logging
├── middleware.py                 # CORS, Request ID, Access logging
├── security.py                   # JWT verification, password hashing utilities
└── db/                           # Database Engine
    ├── base.py                   # SQLAlchemy DeclarativeBase
    ├── session.py                # Async engine & session factory
    └── rls.py                    # Row-Level Security (tenant_id) context manager
```

---

## Request Flow Lifecycle

1. **Client Request**: A visitor sends a message to `POST /v1/widget/stream`.
2. **`features/chat/routes.py`**: Validates input using `features/chat/schemas.py`.
3. **`features/chat/service.py`**:
   - Fetches history via `features/chat/repository.py`.
   - Runs `ai/guardrails/input_guards.py` to ensure message is safe.
   - Calls `ai/graph/graph.py` (LangGraph).
4. **`ai/graph/`**:
   - Executes `understand` node with `ai/llm/`.
   - Executes tools via `ai/tools/` (which queries `ai/retrieval/`).
   - Runs `ai/guardrails/output_guards.py` to verify no hallucinations.
   - Yields stream events.
5. **`features/chat/service.py`**:
   - Persists conversation turns via `features/chat/repository.py`.
   - Emits SSE tokens back to the visitor.

<!-- 
ai/
├── llm/                 # Provider abstraction
│   ├── base.py          # Abstract Base Class: invoke(), astream()
│   ├── groq.py          # Groq implementation (llama-3, etc.)
│   ├── openai.py        # OpenAI implementation (gpt-4o, etc.)
│   └── factory.py       # Switches provider via LLM_PROVIDER env variable
│
├── embeddings/          # Vector embedding generation
│   ├── base.py          # Base interface
│   └── provider.py      # OpenAI / FastEmbed / HuggingFace client
│
├── vectorstore/         # Vector DB abstraction
│   ├── base.py          # Base search & upsert methods
│   └── pinecone.py      # Pinecone namespace & index operations
│
├── retrieval/           # Hybrid Search Engine
│   └── service.py       # Merges Postgres keyword search + Pinecone semantic vectors
│
├── graph/               # The LangGraph State Machine
│   ├── state.py         # The agent's blackboard memory (slots, intent, messages)
│   ├── nodes.py         # Discrete steps: understand(), retrieve(), respond(), act()
│   └── graph.py         # Assembles nodes and conditional edges into the compiled workflow
│
└── prompts/             # The Prompts Vault
    ├── system.py        # Core guide persona & guardrails
    └── templates.py     # Prompt templates & vertical domain packs (e.g. tourism vs medical vs any business it can be any business) -->

<!-- 

    backend/app/
│
├── core/                         # 🛠️ Platform Foundation (Zero business logic)
│   ├── config.py                 # Pydantic Settings & environment variables
│   ├── errors.py                 # Problem+JSON AppError exceptions
│   ├── logging.py                # Structured JSON logger
│   ├── middleware.py             # CORS, Request-ID, Access logs
│   ├── security.py               # Password hashing & JWT token validation
│   └── db/                       # Database engine
│       ├── base.py               # DeclarativeBase
│       ├── session.py            # Async engine & sessionmaker
│       └── rls.py                # Row-Level Security (tenant_id context)
│
├── features/                     # 🏢 Product & Business Capabilities (5-file standard)
│   │
│   ├── auth/                     # Dashboard User Authentication
│   │   ├── routes.py             # /v1/auth/login, /logout, /refresh, /me
│   │   ├── service.py            # Password checks, JWT issuance, token rotation
│   │   ├── repository.py         # User, Membership, PasswordResetRequest queries
│   │   ├── schemas.py            # LoginRequest, TokenResponse, UserResponse
│   │   └── models.py             # User, Membership, PasswordResetRequest tables
│   │
│   ├── tenants/                  # Tenant & API Key Management
│   │   ├── routes.py             # /v1/admin/tenants, /api-keys, /onboarding/activate
│   │   ├── service.py            # Tenant onboarding, domain verification, API keys
│   │   ├── repository.py         # Tenant, TenantDomain, ApiKey queries
│   │   ├── schemas.py            # TenantCreate, ApiKeyCreate, CreatedKeyResponse
│   │   └── models.py             # Tenant, TenantDomain, ApiKey, RefreshToken tables
│   │
│   ├── catalog/                  # [Added] Business Entities (Stays, Tours, Activities, Menus)
│   │   ├── routes.py             # /v1/catalog, /v1/admin/catalog/*, /import/csv
│   │   ├── service.py            # Catalog filters, CSV spreadsheet mapping & ingestion
│   │   ├── repository.py         # CatalogItem, Tag, IngestionJob queries
│   │   ├── schemas.py            # CatalogItemResponse, ColumnMapping, ImportPreview
│   │   └── models.py             # CatalogItem, Tag, CatalogItemTag, IngestionJob tables
│   │
│   ├── knowledge/                # Client Knowledge Base (RAG & Web Scraping)
│   │   ├── routes.py             # /v1/admin/knowledge, /chunks, /crawl, /upload
│   │   ├── service.py            # Document parsing, URL crawler, chunking orchestrator
│   │   ├── repository.py         # KnowledgeDocument, KnowledgeChunk queries
│   │   ├── schemas.py            # DocumentUploadResponse, CrawlRequest, ChunkResponse
│   │   └── models.py             # KnowledgeDocument, KnowledgeChunk, VectorIndexState tables
│   │
│   ├── chat/                     # Visitor Widget & Chat Streaming
│   │   ├── routes.py             # /v1/widget/session, /config, /teaser, /stream (SSE)
│   │   ├── service.py            # Session management, orchestrates call into ai/
│   │   ├── repository.py         # Conversation, Message queries
│   │   ├── schemas.py            # WidgetSessionRequest, WidgetConfigResponse, TurnRequest
│   │   └── models.py             # Conversation, Message tables
│   │
│   ├── leads/                    # [Added] Customer Leads & Enquiries
│   │   ├── routes.py             # /v1/widget/lead, /v1/admin/leads, /export
│   │   ├── service.py            # Lead extraction from chat, deduplication, CSV export
│   │   ├── repository.py         # Lead, LeadEvent queries
│   │   ├── schemas.py            # LeadCreateRequest, LeadResponse, LeadExportFilter
│   │   └── models.py             # Lead, LeadEvent tables
│   │
│   ├── analytics/                # [Added] Admin Dashboard Metrics & Observability
│   │   ├── routes.py             # /v1/admin/overview, /insights, /usage, /traces, /feedback
│   │   ├── service.py            # Metrics aggregation, Langfuse recorder, content gaps
│   │   ├── repository.py         # Feedback, Trace, ToolCall, UsageRecord queries
│   │   ├── schemas.py            # OverviewStatsResponse, UsageResponse, FeedbackResponse
│   │   └── models.py             # Feedback, Trace, ToolCall, UsageRecord, ContentGap tables
│   │
│   └── integrations/             # External Business Channels
│       ├── routes.py             # /v1/integrations/whatsapp, /webhooks
│       ├── service.py            # WhatsApp link builder, webhook triggers
│       ├── repository.py         # Integration credentials queries
│       ├── schemas.py            # WebhookPayload, WhatsAppConfig
│       └── models.py             # IntegrationConfig tables
│
├── ai/                           # 🧠 AI Machinery & Engine (Pure intelligence, no HTTP/DB)
│   │
│   ├── llm/                      # Provider Abstraction
│   │   ├── base.py               # BaseLLMClient interface (invoke, astream)
│   │   ├── groq.py               # Groq provider (Llama-3, etc.)
│   │   ├── openai.py             # OpenAI provider (GPT-4o, etc.)
│   │   ├── gemini.py             # [Added] Gemini provider
│   │   └── factory.py            # Dynamic LLM provider factory
│   │
│   ├── embeddings/               # Text to Vector Embeddings
│   │   ├── base.py               # BaseEmbeddingClient interface
│   │   └── provider.py           # FastEmbed / Hosted / OpenAI embedding client
│   │
│   ├── vectorstore/              # Vector Database Abstraction
│   │   ├── base.py               # BaseVectorStore interface (upsert, query, delete)
│   │   └── pinecone.py           # Pinecone tenant namespace client
│   │
│   ├── retrieval/                # Hybrid Search Engine
│   │   └── service.py            # Postgres keyword search + Pinecone vector search merger
│   │
│   ├── tools/                    # [Added] Agent Tools (Called by LLM)
│   │   ├── base.py               # BaseTool definition
│   │   ├── registry.py           # Scopes tools per tenant
│   │   ├── search_catalog.py     # Search business catalog items
│   │   ├── search_knowledge.py   # Search knowledge chunks / FAQs
│   │   ├── get_contact.py        # WhatsApp & phone handoff link builder
│   │   └── check_availability.py # Real-time availability checker
│   │
│   ├── guardrails/               # [Added] 🛡️ Safety & Anti-Hallucination Layer
│   │   ├── base.py               # BaseGuardrail interface
│   │   ├── input_guards.py       # Prompt injection, jailbreak blocker, input sanitizer
│   │   ├── output_guards.py      # Hallucination blocker, fake price filter, Pydantic validator
│   │   └── domain_policies.py    # Industry policies (Tourism vs Medical vs Steel)
│   │
│   ├── graph/                    # LangGraph Conversational State Machine
│   │   ├── state.py              # AgentState (memory, slots, intent, tool results)
│   │   ├── nodes.py              # Discrete nodes (understand, retrieve, evaluate, respond)
│   │   └── graph.py              # Compiled LangGraph DAG with conditional edges
│   │
│   └── prompts/                  # Prompt Vault & Industry Packs
│       ├── system.py             # Base assistant persona & instructions
│       ├── templates.py          # Dynamic few-shot examples & slot extraction templates
│       └── vertical_packs.py     # Tourism, Steel, Medical prompt definitions
│
└── main.py                       # FastAPI entry point (mounts feature routers & lifespans)
 -->
