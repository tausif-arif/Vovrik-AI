Here is the complete inventory of files that are no longer needed (superseded by the new modular feature architecture). As requested, none of these files have been removed or touched, so you can inspect and verify them yourself.

1. Legacy Router Files (in 

app/api/routers/
)
These files have been unmounted from 

app/main.py
 and their endpoints have been completely migrated into the feature packages:



app/api/routers/admin.py
 (23 KB)

Why it was used: Originally held a monolithic set of operator routes.
Where everything moved:
/overview, /content-gaps, /usage, /traces, /outcomes, /insights $\rightarrow$ 

app/features/analytics/routes.py
/agent (GET, PUT), /onboarding/activate $\rightarrow$ 

app/features/tenants/routes.py
/crawl, /extract-upload $\rightarrow$ 

app/features/knowledge/routes.py
/playground/stream $\rightarrow$ 

app/features/chat/routes.py


app/api/routers/catalog_admin.py
 (4.5 KB)

Why it was used: Handled lead status updates and visitor feedback review queue.
Where it moved:
/leads, /leads/{id}/forward, /feedback, /feedback/{id}/review $\rightarrow$ 

app/features/leads/routes.py


app/api/routers/catalog.py
 (20.7 KB)

Why it was used: Handled items, tags, and spreadsheet import endpoints.
Where it moved:
Completely superseded by 

app/features/catalog/routes.py
 and 

app/features/catalog/service.py
.


app/api/routers/widget.py
 (2.9 KB)

Why it was used: Handled visitor session creation and widget config retrieval.
Where it moved:
POST /v1/widget/session and GET /v1/widget/config $\rightarrow$ 

app/features/chat/routes.py
.


app/api/routers/widget_leads.py
 (8.7 KB)

Why it was used: Handled widget lead capture (/widget/lead), event actions (/widget/events), and ratings (/widget/feedback).
Where it moved:
Completely superseded by 

app/features/leads/routes.py
.


app/api/routers/widget_turn.py
 (31.5 KB)

Why it was used: Contained legacy graph execution and streaming logic.
Where it moved:
Completely superseded by 

app/features/chat/service.py
 and 

app/agent/graph.py
.


app/api/routers/auth.py
 (0.9 KB)

Why it was used: Legacy placeholder auth router.
Where it moved:
Completely superseded by 

app/features/auth/routes.py
.
2. Redundant Services (in 

app/services/
)
These stand-alone utility scripts have been integrated directly into the new feature repositories and services:



app/services/insights.py
 (4.1 KB)
Status: Not imported anywhere. The LLM insight generator logic was absorbed directly into 

app/features/analytics/service.py
.


app/services/auth.py
 (0.7 KB)
Status: Not imported anywhere. All authentication, token verification, and password hashing logic lives in 

app/features/auth/service.py
.


app/services/trace_recorder.py
 (3.0 KB)
Status: Not imported anywhere. Trace recording is handled through 

app/features/analytics/repository.py
 and the LangGraph graph execution callbacks.
3. What IS Active and Should REMAIN
For reference, the following files in app/api/routers/ and app/services/ are actively used and should NOT be touched:



app/api/routers/health.py
: System readiness & liveness probes (/health/live, /health/ready).


app/api/routers/widget_home.py
: Dynamic home screen block provider (/v1/widget/home).
Shared pure helper utilities in app/services/:


catalog_import.py
 (spreadsheet format parsing)


documents.py
 (PDF/HTML/CSV text extractors)


ingest.py
 (sentence-boundary text chunker)


widget_sessions.py
 & 

tokens.py
 (JWT signing)


datasource.py
 & 

retrieval.py
 (vector search fallbacks)


api_keys.py
 & 

tenants.py
 (used by seed and integration tests)
All current operations, automated test suites (18/18 passing), and the client-admin frontend run completely off the new modular app/features/ packages.