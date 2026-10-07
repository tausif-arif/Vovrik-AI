ONBOARDING REWORK — CRITICAL PRODUCT REQUIREMENT

You are fixing the onboarding system of a generic, multi-tenant AI agent platform.

The current implementation is WRONG.

It is behaving like a traditional chatbot builder:
- Business Summary
- Services
- FAQs
- Greeting
- Primary Color
- Quick Action Chips
- WhatsApp Number
- Pre-filled message

This is NOT what this product is.

Do not patch the existing form by adding more fields.
Do not rename the fields.
Do not add hardcoded fields for tourism, steel, medical, ecommerce, hotels, restaurants, etc.

The platform must work for UNKNOWN FUTURE BUSINESSES.
We do not know what businesses will onboard.

==================================================
1. CORE PRODUCT REQUIREMENT
==================================================

The user should provide as little manual information as possible.

Ideal onboarding:

Business enters website URL
        ↓
Platform crawls/analyzes the website
        ↓
AI discovers how the business operates
        ↓
AI builds a structured business understanding
        ↓
Platform identifies what the future agent can answer/do
        ↓
Platform shows a concise review
        ↓
Owner only corrects important mistakes
        ↓
Agent becomes usable

The owner must NOT be required to manually build:
- intents
- entities
- slots
- product schemas
- FAQ lists
- task flows
- conversation flows
- quick actions
- agent rules
- industry-specific fields

The whole purpose of onboarding is to automatically discover these.

==================================================
2. DO NOT ASSUME THE BUSINESS TYPE
==================================================

There must be NO hardcoded business ontology such as:

tourism:
  destinations
  activities
  duration

steel:
  grade
  thickness
  quantity

hospital:
  doctors
  specialties
  appointments

restaurant:
  menu
  tables
  reservations

These are examples of possible businesses, NOT implementation schemas.

The system must dynamically discover the business model from the actual source material.

The architecture must support completely unknown businesses.

==================================================
3. WHAT THE AI SHOULD DISCOVER
==================================================

From the website and available business content, dynamically determine:

A. BUSINESS UNDERSTANDING

- What the business is
- What it offers
- Who it serves
- Locations
- Operating information
- Important policies
- Contact methods
- Any other relevant business facts

B. OFFERINGS / CATALOG

Discover whatever the business actually provides.

Do NOT assume these are "products" or "services".

The platform should use a generic concept such as:

Offering / Business Item

Each discovered item may have dynamically inferred attributes.

Example:

{
  "name": "...",
  "type": "...",
  "description": "...",
  "attributes": {
    "...": "..."
  }
}

The attributes must come from the source data.

C. CUSTOMER TASKS

Infer what visitors are likely trying to accomplish.

Examples may include:
- ask a question
- compare offerings
- request pricing
- check availability
- request a quotation
- make a booking
- contact sales
- get directions
- request support

BUT DO NOT hardcode this list as the supported task model.

Tasks should be discovered and represented generically.

D. REQUIRED INFORMATION

For every discovered task, determine what information is required to complete it.

Example conceptually:

Task:
Request something

Required information:
- item
- quantity
- delivery location

Another business may require completely different information.

The schema must be dynamic.

E. ACTIONS

Discover actions supported by the business.

Examples:
- contact
- call
- WhatsApp
- booking
- enquiry
- quotation
- external system/API action

Do not invent actions that the business does not actually support.

F. KNOWLEDGE

Extract information that the agent can use to answer questions.

This should become real retrievable knowledge, not just a textarea containing scraped text.

==================================================
4. MOST IMPORTANT: DATA MUST FEED THE REAL AGENT
==================================================

The onboarding output must NOT be decorative configuration.

Everything extracted during onboarding must become usable by the backend agent.

For example:

Website
  ↓
Crawler
  ↓
Extraction
  ↓
Structured business model
  ↓
Catalog / knowledge / tasks / actions
  ↓
Database + retrieval indexes
  ↓
Agent runtime
  ↓
Real visitor conversation

If onboarding discovers an offering, the runtime agent must be able to retrieve it.

If onboarding discovers a task, the runtime agent must be able to use it.

If onboarding discovers required information, the runtime agent must be able to collect it conversationally.

If onboarding discovers an action, the runtime agent must be able to invoke that action when appropriate.

Do not create an onboarding-only data structure that the agent never uses.

==================================================
5. OWNER EXPERIENCE
==================================================

The owner should NOT see a huge configuration form.

The onboarding flow has THREE phases:

PHASE 1 — URL INPUT
  The owner pastes a website URL (or domain).
  A single input field. Nothing else required at this step.
  Start crawl immediately on submit.

PHASE 2 — LIVE CRAWL STATUS (visible, real-time)
  Show the crawl progress as it happens.

  SOURCE
  ┌─────────────────────────────┐
  │  🌐  yourcompany.com    ✓  │
  └─────────────────────────────┘

  CRAWLING PAGES                         ● LIVE
  ┌─────────────────────────────────────────────┐
  │  📄  /about              ✓ Indexed          │
  │  📄  /services           ✓ Indexed          │
  │  📄  /products           ✓ Indexed          │
  │  📄  /contact            ⟳ Scanning         │
  │  📄  /faq                ⟳ Scanning         │
  └─────────────────────────────────────────────┘

  1,240 chunks embedded, knowledge ready

  Do NOT ask the owner anything during this phase.
  Let the system do the work.

PHASE 3 — REVIEW SCREEN
  After crawl and extraction, show the owner a review.
  The tone must be:
  "We analyzed your website and understood the following."

  ┌──────────────────────────────────────────────────┐
  │  BUSINESS                                        │
  │  [Detected Name]                                 │
  │  [One-line detected description]                 │
  ├──────────────────────────────────────────────────┤
  │  WHAT WE FOUND                                   │
  │  ✓  12 offerings discovered                      │
  │  ✓  3 locations                                  │
  │  ✓  5 customer tasks inferred                    │
  │  ✓  2 contact / action options (WhatsApp, form)  │
  │  ✓  8 knowledge pages indexed                    │
  ├──────────────────────────────────────────────────┤
  │  DETECTED CAPABILITIES                           │
  │  [dynamic capability cards — see below]          │
  ├──────────────────────────────────────────────────┤
  │  KNOWLEDGE SOURCES                               │
  │  [list of successfully crawled pages]            │
  ├──────────────────────────────────────────────────┤
  │  POTENTIAL ISSUES                  (if any)      │
  │  ⚠  Pricing information not found               │
  │  ⚠  Booking/availability data not detected       │
  └──────────────────────────────────────────────────┘

  [  Looks correct — Activate Agent  ]

  Capability cards are DYNAMIC.
  They are generated from what was discovered, not from templates.
  Each card describes one discovered capability of the agent:
    - what the agent can help with
    - based on which discovered data
    - what action is available (e.g., WhatsApp, enquiry, call)

  The owner can click any item to see details or correct a mistake.
  Correction is the exception, not the norm.

The owner should be able to correct something if needed,
but manual configuration must be the exception, NOT the normal onboarding process.

After clicking "Activate Agent":
- All discovered data is committed to the database.
- The agent runtime is provisioned.
- An embed snippet is shown.
- The agent is immediately usable.

==================================================
6. DO NOT FORCE OWNER TO COMPLETE MISSING DATA
==================================================

If the website does not contain enough information for something:

DO NOT show:

"Please fill Product Schema"
"Please enter 20 FAQs"
"Please configure intents"
"Please configure slots"

Instead:

mark it as unknown/unavailable.

The agent can later:
- answer from available knowledge
- ask the visitor when appropriate
- use connected tools/data
- hand off/contact the business

Onboarding should not become a setup project.

==================================================
7. EXTRACTION MUST BE EVIDENCE-BASED
==================================================

Never invent business information.

Every important extracted fact should have source evidence internally.

Example:

{
  "fact": "...",
  "source_url": "...",
  "confidence": 0.94
}

The owner review can use this evidence when necessary.

Do not hallucinate:
- products
- prices
- locations
- services
- availability
- policies
- capabilities
- actions

==================================================
8. DYNAMIC SCHEMA REQUIREMENT
==================================================

Do NOT create a fixed database schema containing columns such as:

tourism_duration
hotel_room_type
steel_grade
doctor_specialty
restaurant_party_size

That would violate the product architecture.

Use generic structures that can represent arbitrary business domains.

The system should be able to onboard:

- a tourism company
- a steel trader
- a hospital
- a SaaS company
- a manufacturer
- a law firm
- a hotel
- a restaurant
- an educational company
- a completely unknown business

WITHOUT changing application code or adding industry-specific schemas.

==================================================
9. EXISTING IMPLEMENTATION
==================================================

Before changing code:

1. Run the current onboarding.
2. Trace exactly what happens after entering a URL.
3. Identify:
   - crawler
   - extraction pipeline
   - LLM calls
   - prompts
   - schemas
   - database writes
   - retrieval/indexing
   - frontend fields
4. Determine why the current implementation produces a generic chatbot configuration.
5. Reuse working infrastructure where possible.
6. Do not rewrite the entire application unnecessarily.

Do not claim this is fixed until you have actually run the onboarding.

==================================================
10. WHAT THE ONBOARDING OUTPUT MUST PRODUCE IN THE DATABASE
==================================================

After onboarding completes, the following must exist in the real database
and be reachable by the real agent runtime:

A. TENANT BUSINESS PROFILE
   - business name
   - business description
   - business type (inferred generically, not from a hardcoded list)
   - operating information (hours, locations, contact methods)
   - policies and rules
   - source: the crawled/analyzed website URL(s)

B. CATALOG ITEMS (generic offering records)
   Every discovered offering must be stored as a catalog_item row with:
   - tenant_id
   - name
   - entity_type (dynamically inferred, e.g. "service", "product", "package")
   - description
   - attributes (JSONB — dynamic per discovered offering)
   - source_url (evidence)
   - confidence score
   - status (active / low_confidence / unverified)

C. KNOWLEDGE CHUNKS
   Every crawled page must produce knowledge_chunks stored in:
   - PostgreSQL (source text, metadata, source_url)
   - Pinecone (embeddings, namespace = tenant_id)
   These chunks must be retrievable by the agent's search_knowledge tool.

D. CUSTOMER TASKS
   Each inferred customer task must be stored with:
   - task name (generic label)
   - description
   - required information slots (JSONB — dynamic per task)
   - optional information slots (JSONB)
   - linked actions (e.g., WhatsApp, enquiry form, booking)
   - source evidence

E. ACTIONS
   Each discovered action must be stored with:
   - action type (whatsapp / call / form / booking / external_api)
   - action configuration (JSONB — phone number, URL, prefill template, etc.)
   - applicable tasks

F. TENANT DOMAIN PROFILE (for agent system prompt assembly)
   A versioned domain profile record must be written containing:
   - business context summary (for LLM context)
   - discovered capabilities summary
   - agent behavior rules inferred from the business
   This must feed the system prompt construction at agent runtime.

NONE of these may be stored only in memory or only in the onboarding session.
ALL must persist in the database and be immediately usable by the agent.

==================================================
11. CRITICAL PRODUCT TEST

After onboarding, take the generated configuration and start the actual visitor agent.

Ask questions based on information discovered from the website.

Verify:

1. Agent can retrieve discovered business information.
2. Agent can identify relevant offerings.
3. Agent understands the appropriate customer task.
4. Agent collects required information conversationally.
5. Agent does not ask unnecessary questions.
6. Agent can handle contextual follow-up messages.
7. Agent can use discovered actions where supported.
8. Agent never invents unavailable information.
9. The result comes from the actual backend data.
10. No frontend-only fake configuration is involved.

==================================================
12. UX PRINCIPLE

The goal is NOT:

"Give the business owner a powerful configuration panel."

The goal is:

"Give the business owner almost nothing to configure."

The platform should do the difficult work automatically.

The owner should mainly:
REVIEW → CORRECT IF NECESSARY → PUBLISH

==================================================
13. DO NOT MAKE THIS A CHATBOT BUILDER
==================================================

This is the most important instruction.

We are NOT building:

Website
→ scrape text
→ FAQ chatbot
→ greeting
→ quick replies

We are building:

Website
→ understand the business
→ discover its offerings
→ discover customer goals
→ discover required information
→ discover supported actions
→ create structured business knowledge
→ make it usable by the agent

The agent must behave according to the business it discovers.

==================================================
14. FINAL RULE
==================================================

Do not solve this by adding more hardcoded fields.

Do not solve this by adding more manual configuration.

Do not solve this by creating industry-specific schemas.

Do not solve this by making the current chatbot form bigger.

Fix the underlying onboarding architecture so that the platform can understand arbitrary businesses automatically.

Before modifying code, explain the current root cause and identify exactly which existing components will be changed.

Then implement the smallest correct architectural change.

Run the onboarding end-to-end and prove that the generated business understanding reaches the actual agent runtime.

Only report completion after runtime evidence exists.