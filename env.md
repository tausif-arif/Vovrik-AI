# ============================================================
# BACKEND: apps/api/.env.example (FastAPI)
# Never commit the real .env. Keep all secrets server-side only.
# Model IDs are placeholders: verify current IDs in provider docs.
# ============================================================

# ---------- App ----------
APP_NAME=AI Buddy
APP_ENV=development                # development | staging | production
LOG_LEVEL=INFO
API_BASE_URL=http://localhost:8000
WIDGET_CDN_URL=http://localhost:9000/v1/widget.js
# Origins always allowed (admin/dashboard). Tenant sites come from the DB allowlist.
CORS_DEFAULT_ORIGINS=http://localhost:3000

# ---------- Database (Supabase = plain Postgres) ----------
# Pooled connection for the running app (async driver)
DATABASE_URL=postgresql+asyncpg://postgres.<project-ref>:<password>@<pooler-host>:6543/postgres
# Direct connection for Alembic migrations
DATABASE_DIRECT_URL=postgresql+psycopg://postgres:<password>@db.<project-ref>.supabase.co:5432/postgres
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=10

# ---------- Redis (rate limits, session cache, semantic cache, job queue) ----------
REDIS_URL=redis://localhost:6379/0

# ---------- File storage for client documents (S3-compatible, portable) ----------
# Works with Supabase Storage S3 endpoint, AWS S3, Cloudflare R2, MinIO
STORAGE_ENDPOINT_URL=https://<project-ref>.supabase.co/storage/v1/s3
STORAGE_REGION=<region>
STORAGE_BUCKET=tenant-documents
STORAGE_ACCESS_KEY_ID=
STORAGE_SECRET_ACCESS_KEY=
MAX_UPLOAD_MB=25
ALLOWED_UPLOAD_TYPES=pdf,docx,txt,csv,xlsx,md

# ---------- Auth / security ----------
JWT_SECRET=change-me-long-random-64+chars
JWT_ALGORITHM=HS256
ACCESS_TOKEN_TTL_MINUTES=30
REFRESH_TOKEN_TTL_DAYS=14
# Widget session token (issued after public key + origin check)
SESSION_TOKEN_TTL_SECONDS=1800
# Pepper used when hashing tenant API keys before storing
API_KEY_HASH_PEPPER=change-me-another-long-random-string
INTERNAL_ADMIN_EMAIL=you@yourcompany.com

# ---------- LLM providers ----------
# Dev/test: groq. Prod: openai or gemini. Fallback is used on provider failure.
LLM_PROVIDER=groq                  # groq | openai | gemini
LLM_FALLBACK_PROVIDER=             # e.g. gemini (empty in dev)
LLM_FAST_MODEL=<fast-model-id>     # understanding / routing
LLM_STRONG_MODEL=<strong-model-id> # final answer on complex turns
LLM_FALLBACK_MODEL=<model-id>
LLM_TEMPERATURE=0.2
LLM_TIMEOUT_SECONDS=30

GROQ_API_KEY=
OPENAI_API_KEY=
GOOGLE_API_KEY=                    # Gemini

# ---------- Pinecone (vectors + hosted embeddings) ----------
PINECONE_API_KEY=
PINECONE_INDEX_NAME=agent-platform
PINECONE_CLOUD=aws
PINECONE_REGION=<region>
# Pick a multilingual embedding model (Hindi/Hinglish). Changing it later = re-embed everything.
PINECONE_EMBED_MODEL=<multilingual-embed-model>
# One namespace per tenant (tenant_<id>). Documents are separated by metadata, not namespaces.
PINECONE_NAMESPACE_PREFIX=tenant_
RETRIEVAL_TOP_K=12
RERANK_TOP_N=5

# ---------- Agent limits ----------
MAX_AGENT_STEPS=5
MAX_TOKENS_PER_TURN=4000
MAX_MESSAGE_CHARS=1000
MEMORY_LAST_N_TURNS=8
SEMANTIC_CACHE_ENABLED=true
SEMANTIC_CACHE_SIMILARITY=0.95
SEMANTIC_CACHE_TTL_SECONDS=86400

# ---------- Rate limits and quotas (defaults, overridable per tenant) ----------
RATE_LIMIT_PER_IP_PER_MIN=30
RATE_LIMIT_PER_SESSION_PER_MIN=20
DEFAULT_TENANT_DAILY_TOKEN_BUDGET=500000
DEFAULT_TENANT_MONTHLY_CONVERSATIONS=5000

# ---------- Feedback and retention ----------
FEEDBACK_IDLE_SECONDS=60
CHAT_RETENTION_DAYS=90             # medical tenants: set lower via tenant config

# ---------- Observability ----------
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com
# or LangSmith instead:
LANGSMITH_TRACING=false
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=agent-platform
SENTRY_DSN=

# ---------- WhatsApp Meta Cloud API (later phase) ----------
META_WA_PHONE_NUMBER_ID=
META_WA_BUSINESS_ACCOUNT_ID=
META_WA_ACCESS_TOKEN=
META_WA_VERIFY_TOKEN=
META_WA_APP_SECRET=
META_GRAPH_API_VERSION=<current-version>

# ---------- Per-tenant secrets (e.g. client's Laravel API token) ----------
# Stored encrypted in the DB, not here. Only the encryption key lives in .env.
TENANT_SECRETS_ENCRYPTION_KEY=change-me-32-byte-base64-key


# ============================================================
# FRONTEND: apps/web/.env.example (Next.js: admin, client dashboard, hosted chat)
# WARNING: anything prefixed NEXT_PUBLIC_ is visible in the browser.
# Never put LLM keys, Pinecone keys, DB URLs or service keys here.
# ============================================================

NEXT_PUBLIC_APP_URL=http://localhost:3000
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_WIDGET_CDN_URL=http://localhost:9000/v1/widget.js
NEXT_PUBLIC_SENTRY_DSN=

# Server-side only (not exposed to the browser)
API_INTERNAL_URL=http://localhost:8000
SESSION_COOKIE_NAME=app_session
SESSION_COOKIE_SECRET=change-me-long-random-64+chars
SENTRY_AUTH_TOKEN=