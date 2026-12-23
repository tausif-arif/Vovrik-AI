<div align="center">
  <img src="./client-admin/public/vovrik-logo.svg" alt="Vovrik AI Logo" width="76" height="76" />
  <h1>Vovrik AI</h1>
  <p><strong>Autonomous Multi-Tenant AI Agent Platform for Websites, Catalogs &amp; WhatsApp</strong></p>

  <p>
    <img src="https://img.shields.io/badge/Backend-FastAPI_%7C_Python_3.13-009688?style=flat-square" alt="FastAPI" />
    <img src="https://img.shields.io/badge/Frontend-Next.js_16_%7C_React_19-171717?style=flat-square" alt="Next.js" />
    <img src="https://img.shields.io/badge/Orchestration-LangGraph-f97316?style=flat-square" alt="LangGraph" />
    <img src="https://img.shields.io/badge/Database-PostgreSQL_%2B_RLS_%7C_Pinecone-336791?style=flat-square" alt="PostgreSQL + Pinecone" />
  </p>
</div>

---

## Overview

**Vovrik AI** is a production-grade, multi-tenant conversational AI platform built to deploy grounded customer-facing agents across client websites and WhatsApp workspaces.

Each workspace is bound to a single business domain or knowledge corpus. Vovrik AI automatically crawls the site, extracts structured catalog offerings (products, services, events, tools, links, and pricing modes), detects the website's primary brand theme, indexes documentation into semantic chunks, and exposes a lightweight embeddable Web Component widget plus live playground.

---

## Core Capabilities

- **Automated Setup Wizard (`/onboarding`)** — Single-domain onboarding that crawls sitemaps/pages, extracts offerings + URLs + brand colors, preloads existing workspace setups, and previews the live widget side-by-side before activation.
- **Dynamic Product & Service Catalog** — Supports arbitrary offering types (`product`, `service`, `tool`, `event`, `guide`) with optional page URLs, images, flexible pricing modes (`Free / No price`, `Fixed / Starting price`, `Price on request`), per-offering knowledge notes, and custom key-value attributes.
- **Viewable & Editable Knowledge Base** — Upload files (`PDF`, `DOCX`, `CSV`, `TXT`) or ingest URLs; inspect and edit extracted knowledge documents with automatic chunk re-indexing and Pinecone vector sync.
- **Grounded LangGraph Agent + Streaming (`SSE`)** — Real-time token streaming, strict factual grounding (no invented forms/prices/confirmations), multi-provider LLM routing (`Groq`, `OpenAI`, `Gemini`), and unresolved content-gap logging.
- **1-Line Embeddable Web Widget** — Shadow-DOM `<smart-agent-widget>` built with extracted site brand color (with a subtle bluish-white gradient fallback), responsive bottom-right launcher, and origin allowlist security.
- **Workspace Auth & Security** — Signup email OTP verification (Resend transactional HTML templates), Forgot/Reset password flow, JWT + refresh cookie session handling, API key scoping, and tenant-isolated queries.
- **Analytics & WhatsApp Channels** — Live conversation counts, 7-day trend KPIs, high-intent lead tracking, unanswered inquiry queue, and Meta WhatsApp Business webhook + test integration.

---

## Architecture

<p align="center">
  <img src="./client-admin/public/images/vovrik-architecture.png" alt="Vovrik AI Multi-Tenant System Architecture" width="100%" />
</p>

```mermaid
flowchart LR
  Visitor["Website Visitor / WhatsApp"] --> Widget["widget.js / Webhook"]
  Widget --> API["FastAPI Backend (backend/app)"]
  API --> Graph["LangGraph Agent Router"]
  Graph --> LLM["Groq / OpenAI / Gemini"]
  Graph --> PG["PostgreSQL + RLS"]
  Graph --> Pine["Pinecone Vector Store"]
  Admin["Next.js Dashboard (client-admin)"] --> API
```

---

## Repository Structure

```text
.
├── backend/                 # FastAPI API, LangGraph agent, PostgreSQL models, Alembic migrations & pytest suite
├── client-admin/            # Next.js 16 + React 19 dashboard, landing site, setup wizard & widget.js
├── packages/widget/         # Embeddable Web Component widget source
├── .agents/rules/           # Engineering & UI separation standards
└── README.md
```

---

## Quick Start

### 1. Backend API (`backend/`)

Requires Python `3.13`, `uv`, PostgreSQL, and Redis.

```bash
cd backend
cp .env.example .env
# Fill DATABASE_URL, JWT_SECRET, LLM keys, and optional Resend/Pinecone credentials

uv sync --all-extras
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Dashboard (`client-admin/`)

Requires Node.js `20+`.

```bash
cd client-admin
npm install
npm run dev
```

Open `http://localhost:3000`. Empty workspaces automatically open `/onboarding` first until knowledge is added.

---

## Website Embed Snippet

Add the script tag before `</body>` on any registered origin:

```html
<script
  src="https://your-widget-host/widget.js"
  data-tenant="YOUR_WIDGET_PUBLIC_KEY"
  data-api="https://your-api-host"
  async
></script>
```

---

## SEO & Open Graph Configuration

Open Graph and social cards are configured in Next.js App Router:

- **`client-admin/app/layout.tsx`** — Defines `metadataBase`, `openGraph`, `twitter` (`summary_large_image`), and app `icons`. Uses `NEXT_PUBLIC_SITE_URL` (defaults to `https://vovrik.com`).
- **`client-admin/app/page.tsx`** — Overrides landing page title/description and OG tags.
- **`client-admin/app/opengraph-image.tsx`** & **`client-admin/app/twitter-image.tsx`** — Dynamically generates the `1200x630` social share image with the Vovrik AI logo via `next/og`.
- **`client-admin/app/icon.svg`** & **`client-admin/public/vovrik-logo.png`** — Browser favicon and Apple touch icon.

Set in `client-admin/.env.local` for production deployments:

```env
NEXT_PUBLIC_SITE_URL=https://yourdomain.com
NEXT_PUBLIC_API_URL=https://api.yourdomain.com
```

---

## Verification

```bash
# Backend unit & feature tests
cd backend && uv run pytest -q tests/test_agent_brain.py tests/test_auth_otp.py tests/test_app.py tests/test_origins.py tests/test_tokens.py tests/test_kv.py tests/test_api_keys.py tests/test_whatsapp_feature.py tests/unit/

# Frontend typecheck & widget syntax check
cd client-admin && npx tsc --noEmit && node -c public/widget.js
```
