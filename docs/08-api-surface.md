# (f) API surface

FastAPI generates the real OpenAPI; this is the outline it must match. `scripts/generate_types.py` turns it into `packages/shared-types` and CI fails on drift.

## 8.1 Conventions

- JSON everywhere; `POST` for mutations, `GET` for reads. No `PUT`/`PATCH` — a partial update is a `POST .../actions/<name>` because "what fields are legal here" is pack/domain logic, not a merge algorithm.
- Errors: RFC 9457 `application/problem+json` with `type`, `title`, `status`, `detail`, `code` (stable machine code), `trace_id`, `field_errors`.
- Pagination: cursor-based (`?cursor=&limit=`) on every list. Offsets are wrong for traces and conversations.
- Admin auth: `Authorization: Bearer <access>` (30 min). Refresh via HttpOnly cookie through the Next.js BFF only; the API still accepts a refresh token in the body for non-browser clients.
- Widget auth: `X-Widget-Public-Key` on `POST /v1/widget/session`, then `Authorization: Bearer <session_jwt>` (30 min, claims `tid`, `sid`).
- Every response carries `X-Request-Id`; SSE emits the same as the first `meta` event.

## 8.2 Health and ops (no auth)

```
GET  /health/live                     -> {status:"ok"}
GET  /health/ready                    -> {status, checks:{db, kv, llm, vector, tracing}}
GET  /metrics                         -> Prometheus text (PrometheusClient, no extra service)
```

`/health/ready` reports which KV adapter is active (`kv: "redis" | "memory"`). This is how "no Redis in dev" stays honest.

## 8.3 Public widget API (`/v1`) — the only surface a client site touches

```
POST /v1/widget/session
  headers: X-Widget-Public-Key, Origin
  body:    {visitor?: {locale?, timezone?, referrer?}}
  200:     {session_token, expires_in, tenant:{name, locale, timezone},
            widget:{branding, greeting, placeholder_examples[], chips[]},
            rate_limits:{...}}
  errors:  401 invalid_key | 403 origin_not_allowed | 410 tenant_archived | 423 kill_switch

GET  /v1/widget/config
  headers: Bearer session
  200:     {branding, greeting, chips, actions, privacy_notice_url,
            retention_notice, feedback:{tags[]}}

POST /v1/agent/stream                 <-- SSE, the hot path
  headers: Bearer session, Accept: text/event-stream
  body:    {message: str (1..1000), chip_id?: str, location?: {lat,lng},
            message_id?: str (for Last-Event-ID replay)}
  200:     text/event-stream
  events:  meta | status | delta | card | action | chips | lead | error | done
  errors:  401 session_expired | 429 rate_limited | 402 budget_exceeded

POST /v1/leads
  headers: Bearer session
  body:    {lead_type, fields: {...}, item_ids?: uuid[], trace_id?}
  201:     {lead_id, status, forwarded_to?, message}

POST /v1/actions                      <-- every click, logged as a lead event
  headers: Bearer session
  body:    {event_type, target_kind: "tenant"|"item", target_id?, trace_id?, message_id?}
  202:     {accepted: true}

POST /v1/feedback
  headers: Bearer session
  body:    {trace_id, message_id?, rating: 1..5, tags?: string[], comment?: string (max 500),
            trigger: "idle"|"action_click"|"thanks"|"widget_close"}
  201:     {feedback_id}

POST /v1/widget/close                 <-- marks closed_at, finalises retention clock
```

### SSE event shapes

```
event: meta
data: {"request_id":"...","trace_id":"...","session_id":"...","locale":"en","cached":false}

event: status
data: {"phase":"understand"|"search"|"relaxing"|"composing","text":"Checking riverside stays..."}

event: delta
data: {"text":"Two good options near the pagoda..."}

event: card
data: {"card":{"id":"...","type":"stay","item_id":"...","title":"...","price":{"state":"on_request"},
               "subtitle":"...","tags":["riverside"],"actions":[{"kind":"whatsapp","item_id":"..."}]}}

event: action
data: {"actions":[{"kind":"whatsapp","tenant":"...","item_id":"...","label":"..."}]}

event: chips
data: {"chips":[{"id":"chip_1","label":"River view under Rs 2,000","context":{"filters":{"max_price":2000}}}]}

event: error
data: {"code":"llm_unavailable","user_message":"..."}    <-- widget falls back to contact actions

event: done
data: {"trace_id":"...","tokens":1234,"cost_usd":0.0031,"feedback_eligible":true}
```

`error` events are **not** HTTP errors. Once the stream has started, the only way to communicate failure is an event, and the payload always contains a user-safe `user_message`.

## 8.4 Admin API (`/v1/admin`) — internal admin and client dashboard

```
# auth
POST   /v1/admin/auth/login              {email, password} -> {access_token, user, tenants[]}
POST   /v1/admin/auth/refresh            (cookie or body) -> {access_token}
POST   /v1/admin/auth/logout             revokes the refresh family
GET    /v1/admin/auth/me                 -> {user, memberships[], is_internal_admin}

# tenants (owner/staff; tenant-scoped by JWT + membership re-checked in DB)
GET    /v1/admin/tenants                 ?q&status  (internal_admin only)
POST   /v1/admin/tenants                 create
GET    /v1/admin/tenants/{tenant_id}
POST   /v1/admin/tenants/{tenant_id}/actions/update
POST   /v1/admin/tenants/{tenant_id}/actions/kill-switch   {enabled, reason}
POST   /v1/admin/tenants/{tenant_id}/actions/rotate-widgets-key
GET    /v1/admin/tenants/{tenant_id}/embed-snippet        -> the <script> tag + allowed origins

# catalog
GET    /v1/admin/tenants/{tenant_id}/catalog
       ?entity_type&status&q&tag&min_price&max_price&updated_since&cursor&limit
POST   /v1/admin/tenants/{tenant_id}/catalog
GET    /v1/admin/tenants/{tenant_id}/catalog/{item_id}
POST   /v1/admin/tenants/{tenant_id}/catalog/{item_id}/actions/update
POST   /v1/admin/tenants/{tenant_id}/catalog/{item_id}/actions/archive
POST   /v1/admin/tenants/{tenant_id}/catalog/actions/bulk-update
GET    /v1/admin/tenants/{tenant_id}/catalog/actions/export   -> CSV

# ingestion
POST   /v1/admin/tenants/{tenant_id}/ingestions            {source_type, source_ref?}
POST   /v1/admin/ingestions/{job_id}/actions/map-columns    LLM suggestion (returns suggestion, changes nothing)
POST   /v1/admin/ingestions/{job_id}/actions/confirm-map    {column_mapping, tag_suggestions_confirmed}
GET    /v1/admin/ingestions/{job_id}                        status + counts
GET    /v1/admin/ingestions/{job_id}/rows                  ?decision&cursor
POST   /v1/admin/ingestions/{job_id}/actions/run
POST   /v1/admin/ingestions/{job_id}/actions/cancel

# knowledge
GET|POST         /v1/admin/tenants/{tenant_id}/knowledge/documents
GET|PATCH|DELETE /v1/admin/tenants/{tenant_id}/knowledge/documents/{doc_id}
POST   /v1/admin/tenants/{tenant_id}/knowledge/documents/{doc_id}/actions/reindex

# leads and conversations
GET    /v1/admin/tenants/{tenant_id}/leads            ?status&type&created_since&cursor
GET    /v1/admin/tenants/{tenant_id}/leads/{lead_id}
POST   /v1/admin/tenants/{tenant_id}/leads/{lead_id}/actions/forward
GET    /v1/admin/tenants/{tenant_id}/conversations    ?status&rating&cursor
GET    /v1/admin/tenants/{tenant_id}/conversations/{conversation_id}   messages + traces
GET    /v1/admin/tenants/{tenant_id}/content-gaps     zero-result report
GET    /v1/admin/tenants/{tenant_id}/usage            ?bucket=day|month

# prompt + pack config
GET    /v1/admin/tenants/{tenant_id}/domain-profile
POST   /v1/admin/tenants/{tenant_id}/domain-profile              create new version
POST   /v1/admin/domain-profiles/{version_id}/actions/activate
GET    /v1/admin/tenants/{tenant_id}/prompt-versions             list versions, never edit
POST   /v1/admin/tenants/{tenant_id}/prompt-versions
POST   /v1/admin/prompt-versions/{version_id}/actions/activate
POST   /v1/admin/prompt-versions/{version_id}/actions/rollback-to

# feedback review
GET    /v1/admin/tenants/{tenant_id}/feedback/review-queue   ?rating&tag&cursor
POST   /v1/admin/feedback/{feedback_id}/actions/review       {status, note}
POST   /v1/admin/feedback/{feedback_id}/actions/promote-to-eval
```

## 8.5 Internal API (`/v1/internal`) — us, `internal_admin` only

```
GET    /v1/internal/tenants                       all tenants + status + spend
POST   /v1/internal/tenants/{tenant_id}/actions/kill-switch
GET    /v1/internal/tenants/{tenant_id}/traces     ?status&zero_result&slow&cursor
GET    /v1/internal/traces/{trace_id}              understanding, tool calls, timings, tokens, cost
GET    /v1/internal/traces/{trace_id}/playground-replay   rerun the same input, diff the output
POST   /v1/internal/playground                     run a turn without a session, no persistence
POST   /v1/internal/tenants/{tenant_id}/evals/runs        {suite, provider, model}
GET    /v1/internal/eval-runs/{run_id}                     results + failures
POST   /v1/internal/eval-runs/{run_id}/actions/compare    against another run
POST   /v1/internal/jobs/reindex                 {tenant_id?, full: bool}
POST   /v1/internal/jobs/prune-chats             {tenant_id?}
GET    /v1/internal/jobs/{job_id}
GET    /v1/internal/packs                         registered packs + versions
```

## 8.6 Service API (`/v1/server`) — server keys with scopes

For a client backend (e.g. Laravel) that wants data without the widget. Auth: `X-Server-Key`, tenant resolved from the key, never from the body.

```
POST /v1/server/catalog/search     scope=catalog:read
GET  /v1/server/catalog/{item_id}  scope=catalog:read
POST /v1/server/leads              scope=leads:write
POST /v1/server/availability/query scope=catalog:read   -> forwards to the tenant's own system
```

## 8.7 Contract guarantees

- `schemas/response.py` is the single source of truth for what the widget can render. Adding a field is a minor change; changing a type or removing a field is breaking and needs a version bump on the widget path.
- Card types are pack-declared. The widget renders `unknown` card types as a plain text card rather than crashing.
- The public API never returns `catalog_item.attributes` keys the pack has not declared as renderable.
- Every list endpoint returns `{items: [...], next_cursor: string|null}` — never a bare array.
