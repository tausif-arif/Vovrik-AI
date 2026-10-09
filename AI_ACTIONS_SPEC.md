# AI Actions Architecture & Implementation Specification

> **Feature Name:** AI Actions (Live Business API Connectors)  
> **Status:** Roadmap / Planned  
> **Target Package:** `backend/app/features/actions/` & `client-admin/features/actions/`  
> **Design Philosophy:** Zero direct database access, zero custom coding per client, secure server-to-server communication driven by plain English descriptions.

---

## 1. Executive Summary & Problem Statement

### The Problem
* Businesses want the AI agent to do more than answer generic static FAQs. They need the agent to look up real-time information:
  * *"Where is my marathon finisher certificate?"*
  * *"Is Dr. Sharma available on Tuesday at 4 PM?"*
  * *"Do you have Nike Air Max 90 in size 10 in stock?"*
  * *"Cancel my table reservation #402."*
* However, **giving an external SaaS direct database access (ports, passwords, connection strings) is insecure, impractical, and rejected by all CTOs.**
* Furthermore, **no client will write a custom, complex API just for a chatbot.** They either already have existing website endpoints or basic webhooks.

### The Solution: "AI Actions"
Instead of database passwords or custom bot APIs, **Smart Agent** provides a user-friendly **AI Actions** system:
1. The business enters their existing website API endpoint in the dashboard.
2. The business provides a **1-sentence plain English description** of when the AI should call it.
3. The AI agent reads the description at runtime, extracts the required parameters from the conversation (phone, name, order ID), calls the client's API securely over HTTPS, and speaks the answer naturally to the user.

---

## 2. Core Architecture & Data Flow

```
Customer (Web Widget / WhatsApp)
       │  "Where is my finisher certificate? Phone: 9876543210"
       ▼
Smart Agent Core (LangGraph Agent)
       │
       ├── Reads Tenant's Registered AI Actions
       │   [Action: "Find Certificate", Description: "When user asks for certificate using phone"]
       │
       ▼
Dynamic Tool Execution (backend/app/features/actions/service.py)
       │
       ├── Extracts: { "phone": "9876543210" }
       ├── Decrypts Secret Token from DB (AES-256)
       │
       ▼
Secure Outbound HTTPS Call
GET https://client-event.com/api/certificates?phone=9876543210
Headers: {
   "Authorization": "Bearer sec_9842xyz...",
   "User-Agent": "SmartAgent-Bot/1.0",
   "X-SmartAgent-Tenant": "tenant_123"
}
       │
       ▼
Client Website / Server (Within Client's Own Private VPC)
       │  Queries their own private DB safely!
       ▼
Client Server Returns JSON:
{
  "success": true,
  "bib_number": 402,
  "download_url": "https://client-event.com/certs/402.pdf"
}
       │
       ▼
AI Agent Speaks to Customer:
"Congratulations! Your bib was #402. You can download your finisher certificate here: https://client-event.com/certs/402.pdf"
```

---

## 3. Database Schema

Following our PostgreSQL + SQLAlchemy + Alembic migration standard:

```sql
-- Table: tenant_actions
CREATE TABLE tenant_actions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id VARCHAR NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,                    -- e.g. "Lookup Marathon Certificate"
    description TEXT NOT NULL,                    -- e.g. "Trigger when user asks for finisher certificate or bib number using phone"
    url TEXT NOT NULL,                            -- e.g. "https://my-event.com/api/certs"
    http_method VARCHAR(10) NOT NULL DEFAULT 'GET', -- 'GET', 'POST', 'PUT', 'DELETE'
    
    -- Authentication & Security
    auth_type VARCHAR(20) NOT NULL DEFAULT 'bearer', -- 'none', 'bearer', 'api_key_header', 'hmac'
    encrypted_auth_token TEXT,                    -- AES-256 encrypted token (never plaintext)
    header_name VARCHAR(50) DEFAULT 'Authorization', -- Header key name if custom
    
    -- Status & Controls
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    timeout_seconds INTEGER NOT NULL DEFAULT 5,
    
    -- Execution Tracking
    last_tested_at TIMESTAMPTZ,
    last_test_status VARCHAR(20),                 -- 'success', 'failed', 'never_tested'
    
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_tenant_actions_tenant_id ON tenant_actions(tenant_id);
```

---

## 4. Security & Cryptographic Standards

### 1. Encryption at Rest (AES-256-GCM)
* Raw client tokens are **NEVER** stored in plain text.
* On write:
  ```python
  encrypted = encrypt_secret(raw_token, master_key=settings.ENCRYPTION_SECRET_KEY)
  ```
* On execution:
  ```python
  decrypted = decrypt_secret(encrypted, master_key=settings.ENCRYPTION_SECRET_KEY)
  ```

### 2. Zero-Leak Dashboard UI (Write-Only)
* In the frontend UI (`client-admin`), the full token is never returned by the `GET /actions` API.
* The API only returns masked previews: `sec_••••••••••••9a2f`.
* If the user updates the action without re-entering the token, the existing encrypted token remains untouched.

### 3. Alternative Enterprise Standard: HMAC Request Signing
For enterprise clients who do not want to provide any tokens:
* Smart Agent generates a unique `webhook_signing_secret` for the tenant.
* Outbound requests include an HMAC-SHA256 signature:
  ```http
  X-SmartAgent-Signature: t=1728500000,v1=9f8a3b2c1d0e...
  ```
* The client's server verifies that the payload was signed by Smart Agent's secret.

---

## 5. Implementation Roadmap

### Phase 1: Backend Feature Module (`backend/app/features/actions/`)
Following the Smart Agent **5-File Feature Architecture Standard**:

1. [`app/features/actions/models.py`](file:///Users/apple/code/smart-agent/backend/app/features/actions/models.py):
   * `TenantAction` SQLAlchemy model with RLS isolation.
2. [`app/features/actions/schemas.py`](file:///Users/apple/code/smart-agent/backend/app/features/actions/schemas.py):
   * `ActionCreate`, `ActionUpdate`, `ActionRead`, `ActionTestRequest`, `ActionTestResponse`.
3. [`app/features/actions/repository.py`](file:///Users/apple/code/smart-agent/backend/app/features/actions/repository.py):
   * Parameter-bound queries: `get_actions_by_tenant`, `get_active_actions`, `create_action`, `update_action`, `delete_action`.
4. [`app/features/actions/service.py`](file:///Users/apple/code/smart-agent/backend/app/features/actions/service.py):
   * `test_action_connection()`: executes a dry-run test call to verify client endpoint.
   * `execute_tenant_action()`: handles parameter formatting, timeout limits (max 5s), and error sanitization.
5. [`app/features/actions/routes.py`](file:///Users/apple/code/smart-agent/backend/app/features/actions/routes.py):
   * `GET /actions`: list actions for the authenticated tenant.
   * `POST /actions`: create new action.
   * `PUT /actions/{id}`: update existing action.
   * `DELETE /actions/{id}`: delete action.
   * `POST /actions/{id}/test`: test connection and verify response.

---

### Phase 2: LangGraph Dynamic Tool Generation (`backend/app/agent/`)

1. **Tool Converter (`backend/app/agent/dynamic_actions.py`):**
   * Before running the agent turn, fetch `tenant_actions` where `is_active = true`.
   * For each action, construct a LangChain `StructuredTool` dynamically:
     ```python
     tool = StructuredTool.from_function(
         coroutine=lambda **kwargs: action_service.execute(action, kwargs),
         name=slugify(action.name),
         description=action.description,
         args_schema=DynamicPydanticModel(action)
     )
     ```
2. **LangGraph State Integration:**
   * Pass dynamic tools into the agent state node alongside built-in tools (`search_catalog`, `search_knowledge`).
   * When user intent matches the action description, LangGraph triggers the tool call seamlessly.

---

### Phase 3: Dashboard UI in Next.js (`client-admin`)

1. **Screen Location:**
   * Route: `/dashboard/integrations/actions` or Settings tab: `AI Actions`.
2. **Components to Build:**
   * `ActionsListTable.tsx`: Shows all configured actions, HTTP method badges (`GET` / `POST`), active toggle switch, and last test status.
   * `ActionModal.tsx`: Clean form with:
     * Action Name
     * Description (with helper hints: *"e.g. When customer asks for their booking status with phone"*)
     * API Endpoint URL
     * Method selector (GET / POST)
     * Auth Token input (masked)
     * `[ Test Connection ]` button with live JSON response preview.
3. **UX Polish:**
   * One-click test with instant green badge: *"200 OK - Connected in 180ms"*.

---

## 6. Real-World Integration Verification Scenarios

| Business Vertical | Action Name | Description | Endpoint | AI Trigger Example |
| :--- | :--- | :--- | :--- | :--- |
| **Marathon / Events** | `find_certificate` | *"When user asks for finisher certificate or bib using phone number"* | `GET https://event.com/api/cert` | *"Where is my certificate? Phone is 9876543210"* |
| **Medical Clinic** | `check_doctor_slots` | *"When patient asks for available doctor appointment slots on a date"* | `GET https://clinic.com/api/slots` | *"Is Dr. Sharma free on Tuesday afternoon?"* |
| **E-Commerce** | `track_order` | *"When customer asks for order status, tracking link, or delivery date"* | `GET https://shop.com/api/orders/track` | *"Where is my package #8402?"* |
| **Car Dealership** | `book_test_drive` | *"When customer wants to book a test drive with name, phone, car, and date"* | `POST https://cars.com/api/test-drives` | *"Book a test drive for the Tesla Model 3 tomorrow at 2 PM"* |

---

## 7. Definition of Done Checklist

- [ ] Database migration `0006_tenant_actions.py` added and tested.
- [ ] AES-256 token encryption and decryption utilities implemented.
- [ ] 5-file module in `app/features/actions/` with full tenant RLS test coverage.
- [ ] Dynamic tool generator added to LangGraph agent pipeline.
- [ ] Next.js `client-admin` screen with "Test Connection" simulator.
- [ ] 100% unit and integration test pass rate with zero mock data.
