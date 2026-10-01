# Smart Agent - Product Gap Analysis

This document outlines the remaining features and architectural requirements needed to fully satisfy the product vision defined in `app.md`. 

The recent frontend updates implemented the **Client Dashboard Onboarding Flow** and the **App Shell Redesign**, but significant core engine and infrastructure work remains.

---

## 1. Core Engine & Agent Behavior (LangGraph)
*Reference: `app.md` lines 43-59*
- **Current State:** The backend currently likely uses a basic conversational chain.
- **Required:** Implement the exact **LangGraph state machine**: `understand -> plan -> evaluate -> respond`.
- **Missing Features:**
  - **Structured Understanding Step:** The first node must extract intents, hard/soft constraints, implicit needs, and conversational references.
  - **Relaxation Logic:** The agent must gracefully relax soft constraints when it finds 0 results, before responding to the user.
  - **Semantic Cache:** Cache common repeated queries per-tenant using Redis.

## 2. Vertical Packs Abstraction
*Reference: `app.md` lines 34-41, 86-89*
- **Current State:** The tenant selects a "vertical" string, but it doesn't change the underlying backend logic.
- **Required:** Create physical `Vertical Pack` modules (e.g., `tourism`, `steel_trader`).
- **Missing Features:**
  - Vertical-specific database entity schemas and filters (e.g., `distance_to_landmark` for Tourism, `grade/size/quantity` for Steel).
  - Vertical-specific base prompt fragments, guardrails, and action policies (e.g. Steel must default to RFQ, never invent prices).

## 3. Embeddable Web Component Widget
*Reference: `app.md` lines 74-78*
- **Current State:** We have the Next.js `HostedChat` playground for testing.
- **Required:** A standalone, framework-agnostic JavaScript bundle (`widget.js`).
- **Missing Features:**
  - Implemented as a Web Component with Shadow DOM to prevent CSS bleeding on client websites.
  - API Gateway validates the public key + Origin headers before issuing a short-lived session JWT.
  - Dynamic chip generation and multi-layer interest chips based on tenant config.

## 4. Hybrid Retrieval & RAG (Pinecone)
*Reference: `app.md` lines 27, 60-63*
- **Current State:** Basic CRUD for Knowledge and Catalog exists in the dashboard.
- **Required:** Implement the `DataSource` interface combining Postgres and Pinecone.
- **Missing Features:**
  - Sync Postgres catalog data to Pinecone (one index, metadata filters per tenant).
  - Select and integrate a multilingual embedding model for Hindi/Hinglish.
  - Implement structured SQL filtering merged with semantic vector search.

## 5. Observability, Traces, & Feedback
*Reference: `app.md` lines 20, 71-73*
- **Current State:** Traces and feedback tabs exist in the UI but lack deep backend integration.
- **Required:** LangSmith/Langfuse integration.
- **Missing Features:**
  - Every agent turn must be logged with token usage, latency, tool results, and costs.
  - The UI must trigger the end-of-conversation rating system (Stars + Quick Tags).
  - Generate the **Content Gaps report** by querying traces for zero-result responses.

## 6. Advanced Client Dashboard Features
*Reference: `app.md` lines 80-84*
- **Current State:** CRUD tables, Onboarding Wizard, and Playground are built.
- **Required:** The remaining complex UI workflows.
- **Missing Features:**
  - **LLM-Assisted CSV Import:** The CSV import must intelligently map user columns to the vertical schema and suggest tags (human confirms).
  - **Live Branding Preview:** Allow changing the agent's primary color (`brand_color`) and immediately see it reflect in the playground.
  - **Quotas & Metering:** Monthly usage tracking (cost/tokens) and a per-tenant kill switch.

## 7. CI/CD & Golden Evals
*Reference: `app.md` lines 91-97*
- **Current State:** Missing.
- **Required:** An LLM-judge pipeline running in CI.
- **Missing Features:**
  - 50-100 real test queries per tenant run against both Groq (dev) and OpenAI/Gemini (prod).
  - Automated tests proving strict tenant isolation (Tenant A cannot read Tenant B's vectors/database).

---
### Next Steps to proceed:
1. Initialize the **LangGraph orchestrator** in the FastAPI backend.
2. Build the **Tourism Vertical Pack** schemas and prompts.
3. Integrate **Pinecone** and set up the hybrid retrieval `DataSource` tools.
