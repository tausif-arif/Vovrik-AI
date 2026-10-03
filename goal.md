# BACKEND-ONLY IMPLEMENTATION CONTRACT

You are working on the existing backend of the AI Agent Platform described in `MASTER_SPEC.md`.

## OBJECTIVE

Make the EXISTING backend a real, coherent, independently testable backend.

I will test it directly through Swagger/OpenAPI.

DO NOT work on the frontend.

DO NOT work on the widget.

DO NOT work on dashboard UI.

DO NOT redesign the frontend.

DO NOT build frontend workarounds.

The backend must be correct BEFORE frontend work begins.

---

# 1. EXISTING CODEBASE — DO NOT REBUILD

There is already substantial backend code.

First understand what exists.

Do not create a new backend architecture.

Do not rewrite working services.

Do not create parallel implementations.

Do not create `v2` versions of existing services merely to avoid fixing the current implementation.

Do not replace working code without evidence that it is incorrect.

Trace the existing implementation and repair it.

---

# 2. FIRST TASK: BACKEND AUDIT

Before making application changes, inspect the entire backend.

Identify the actual implementation of:

* FastAPI application
* configuration
* environment handling
* authentication
* users
* tenants
* authorization
* database
* SQLAlchemy
* Alembic
* repositories
* services
* conversations
* messages
* agent
* LangGraph
* agent state
* context handling
* task/slot handling
* LLM provider layer
* retrieval
* PostgreSQL retrieval
* Pinecone retrieval
* tools
* response schemas
* fallback handling
* ingestion
* knowledge
* catalog
* leads
* feedback
* usage
* observability
* rate limiting
* health checks

Understand how these components actually connect.

Do not assume a component works because its code exists.

---

# 3. RUN THE REAL BACKEND

Start the existing backend using its actual project configuration.

Verify:

```text
FastAPI starts
Swagger opens
database connects
migrations work
environment configuration loads
existing endpoints respond
```

Use the real configured services.

Do not replace services with mocks just to make the server start.

If something fails, identify the real cause.

---

# 4. SWAGGER IS THE PRIMARY INITIAL TEST INTERFACE

At this stage, every important backend capability must be testable independently through Swagger/OpenAPI.

The backend should expose clear API operations for the functionality already defined by the product specification.

I should be able to:

```text
authenticate
→ obtain authentication context
→ identify/select tenant
→ create/use a conversation
→ send a user message
→ execute the real agent
→ receive the structured agent response
```

I should NOT need the frontend to test whether the agent works.

---

# 5. CREATE A CLEAR BACKEND API CONTRACT

Inspect the existing endpoints first.

If an endpoint already exists and is usable, preserve it.

If an endpoint exists but is broken, repair it.

If a required backend capability genuinely has no endpoint, add the minimum endpoint necessary.

Do not create duplicate endpoints for the same operation.

The API should clearly expose the backend's real domain behavior.

---

# 6. AGENT API

The backend must provide a real API operation for sending a conversational message.

Conceptually:

```text
POST /conversations/{conversation_id}/messages
```

or the equivalent endpoint already present in the repository.

The exact route should follow the existing architecture.

The endpoint must:

```text
receive user message
        ↓
load conversation context
        ↓
resolve tenant
        ↓
execute real LangGraph
        ↓
perform real context/task handling
        ↓
perform real retrieval/tools when required
        ↓
call configured LLM
        ↓
validate response
        ↓
persist conversation state/messages
        ↓
return structured response
```

It must NOT simply:

```text
POST request
↓
LLM
↓
plain text
```

---

# 7. STRUCTURED RESPONSE

The backend must return a stable structured response contract.

The response should support the product's rich response types, including where applicable:

```text
text
chips
stepper
date_range
cards
itinerary
summary_confirm
contact_actions
```

Do not make the frontend parse business meaning from arbitrary text.

For example, the backend should explicitly represent:

```json
{
  "blocks": [
    {
      "type": "text",
      "content": "..."
    }
  ]
}
```

rather than forcing the frontend to interpret:

```text
"How many days are you staying?"
```

as a question merely because of its wording.

Use the existing response contract if one already exists.

Do not create a second response schema unnecessarily.

---

# 8. REAL DATA ONLY

The backend must use the real configured data sources.

Business facts must come from:

```text
PostgreSQL
Pinecone
real configured tools
real APIs
```

depending on the operation.

Do not use:

```text
hardcoded business arrays
fake catalog objects
fake database responses
random generated IDs
mock agent responses
placeholder business information
```

Seed data is allowed only through the project's seed mechanism.

Application code must not contain fake production data.

---

# 9. AGENT CONTEXT MUST BE SERVER-SIDE

Conversation context must be maintained by the backend.

The backend must be able to determine:

```text
conversation
tenant
recent messages
current task
current state
previous question
known slots
retrieval context
```

from persisted/server-side state.

Do not depend on the frontend to send hidden state that the backend should own.

The backend must remain correct when called directly from Swagger.

---

# 10. TASKS AND SLOTS

The agent must support the task-oriented architecture defined by `MASTER_SPEC.md`.

Task definitions should be configuration/data driven where the existing architecture requires this.

Required information must be tracked as structured state.

For any task:

```text
task
required slots
optional slots
filled slots
missing slots
current question
task status
```

must be represented explicitly.

Do not implement task handling as a collection of keyword `if/else` statements.

---

# 11. CONTEXTUAL SHORT ANSWERS

The backend must resolve short answers using conversation context.

For example, if the backend previously asked a question and the next message is only:

```text
4days
```

the backend must interpret it using:

```text
previous question
current task
missing slot
conversation history
```

It must not treat the raw short message as an independent search query.

This must work entirely through the backend API and be testable from Swagger.

---

# 12. RETRIEVAL

Verify the existing retrieval implementation.

Determine whether it actually performs:

```text
structured retrieval
+
semantic retrieval
+
merge/rerank
+
constraint handling
```

where required by the product.

Do not assume Pinecone is being used simply because Pinecone code exists.

Trace the actual runtime execution.

If the current implementation is incomplete, repair it using the existing architecture.

---

# 13. GROUNDING

The backend must prevent the LLM from inventing business entities.

Where the LLM identifies entities, the backend must validate/hydrate them against the real database or appropriate source.

For example:

```text
LLM
 ↓
entity/catalog ID
 ↓
backend validation
 ↓
database lookup
 ↓
real entity
 ↓
response
```

Never blindly trust generated business objects.

---

# 14. FALLBACK

Fallback must be a controlled backend state.

Do not allow multiple competing response paths.

A single user request must result in one authoritative response.

Do not emit:

```text
fallback
+
generated answer
+
another unrelated question
```

for the same turn.

Fallback should occur only when the backend genuinely cannot produce a grounded answer after the appropriate processing/retrieval path.

---

# 15. TENANT ISOLATION

Every tenant-owned backend operation must enforce tenant isolation.

Verify isolation across:

```text
API
database queries
repositories
agent state
conversation
retrieval
Pinecone namespace
catalog
knowledge
leads
configuration
```

A tenant identifier supplied by the client must not be blindly trusted if the authenticated user's authorization context determines the tenant.

Add automated cross-tenant tests.

---

# 16. DATABASE

Use the existing:

```text
PostgreSQL
SQLAlchemy 2 async
Alembic
```

architecture where already established.

Do not introduce another ORM.

Do not bypass the repository/service architecture without a real reason.

Check:

* migrations
* foreign keys
* tenant relationships
* indexes
* constraints
* transaction handling
* async sessions
* seed behavior

The backend must work against a real database.

---

# 17. LLM PROVIDER

Use the existing provider abstraction.

Verify:

```text
provider
model
configuration
timeouts
errors
token usage
```

The backend must actually call the configured provider.

Do not return fake responses when the provider fails.

If provider configuration is missing, report the exact configuration problem.

Do not silently substitute fake output.

---

# 18. OBSERVABILITY

For an agent request, make it possible to determine:

```text
request/conversation ID
tenant
task/intent
state
slots
retrieval
tools
LLM provider
model
tokens where available
latency
fallback
response
```

Use the existing observability architecture where present.

Do not invent fake metrics.

---

# 19. BACKEND TESTING

Create/run backend tests around the real API and important agent behavior.

Prioritize:

### API tests

* authentication
* tenant authorization
* conversation creation/loading
* message submission
* response schema

### Agent tests

* context preservation
* task detection
* slot extraction
* contextual short answers
* retrieval
* grounded responses
* fallback
* rich response contract

### Database tests

* persistence
* relationships
* tenant isolation

### Integration tests

At least one test must exercise the actual flow:

```text
API
→ backend
→ agent
→ database
→ configured LLM/retrieval where applicable
→ structured response
```

Do not make all tests pass by mocking the entire agent.

---

# 20. SWAGGER ACCEPTANCE

After backend work, I should be able to open Swagger and manually test the system without the frontend.

The minimum successful flow should look like:

```text
1. Authenticate
2. Establish tenant context
3. Create/open conversation
4. Send message
5. Receive structured response
6. Send follow-up message
7. Backend remembers previous context
8. Receive next structured response
```

The response must represent actual backend state and real data.

---

# 21. DO NOT TOUCH FRONTEND

During this task:

DO NOT modify:

```text
Next.js UI
React components
widget UI
CSS
frontend state
frontend routing
frontend design
dashboard layout
```

unless a backend/API change requires updating generated API types or equivalent shared contracts.

If frontend work appears necessary, STOP and report the backend contract that is missing.

---

# 22. CHANGE MINIMALLY

Before changing a file:

1. Understand why it is involved.
2. Identify callers/dependencies.
3. Determine the smallest correct change.
4. Make the change.
5. Run relevant tests.
6. Verify through Swagger/API/integration test.

Do not refactor unrelated code.

Do not rename large portions of the project.

Do not reorganize folders for cosmetic reasons.

Do not add libraries unless genuinely required.

---

# 23. NO CLAIMS WITHOUT EVIDENCE

Never report:

`Backend complete`

merely because code was written.

Completion requires actual evidence.

Report:

```text
Backend area
Current status
Files changed
Why changed
Tests executed
Swagger/API verification
Actual result
Known limitations
```

If something cannot be tested because of an external dependency or missing configuration, state the exact blocker.

---

# 24. STOP CONDITION

Do not continue into frontend development.

Do not continue into widget development.

Do not continue into dashboard development.

Do not start unrelated product phases.

Stop when the backend reaches a coherent, Swagger-testable state.

The goal of this task is:

```text
EXISTING BACKEND
      ↓
UNDERSTAND
      ↓
TRACE
      ↓
REPAIR
      ↓
REAL DATABASE
      ↓
REAL AGENT
      ↓
REAL RETRIEVAL
      ↓
REAL LLM
      ↓
REAL STRUCTURED API
      ↓
SWAGGER VERIFICATION
```

The backend must become the stable foundation that the frontend can later consume.

Do not optimize for number of files changed.

Optimize for **correct runtime behavior backed by evidence**.
