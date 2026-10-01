# (g) Agent graph spec

LangGraph 1.2, targeting the verified API: `StateGraph(state_schema, context_schema=...)`, `add_node(..., retry_policy=, error_handler=, timeout=)`, `compile(checkpointer=)`.

## 9.1 The graph

```mermaid
graph TD
    START([turn input]) --> U[understand]
    U --> GUARD{guardrails ok?}
    GUARD -->|no| RESPOND
    GUARD -->|yes| PLAN[plan + tool calls]
    PLAN --> EXEC[execute tools in parallel]
    EXEC --> EVAL[evaluate: enough? relevant?]
    EVAL -->|good| RESPOND[compose]
    EVAL -->|weak, soft constraint to drop| RELAX[relax constraints]
    RELAX --> EXEC
    EVAL -->|weak, material gap| ASK[ask exactly one question]
    ASK --> RESPOND
    EVAL -->|zero results, nothing to relax| RESPOND
    RESPOND --> FINAL[finalize]
    FINAL --> END([end])
    FINAL -.tool: capture_lead.-> LEAD[(lead)]
    FINAL -.tool: handoff_to_human.-> LEAD
```

Node budget: `max_agent_steps` (tenant setting, default 6) counts `execute` iterations. Exceeding it routes to `finalize` with a `budget_exceeded` reason, and the response says so honestly and offers a human. There is no path in this graph that can loop forever.

## 9.2 Graph state

```python
class AgentState(TypedDict, total=False):
    # identity
    tenant_id: str
    session_id: str
    conversation_id: str
    trace_id: str
    locale: str
    channel: str
    # input
    user_message: str
    chip_context: dict[str, Any] | None
    location: dict[str, float] | None
    # memory
    history: list[dict[str, Any]]
    slots: dict[str, Any]
    rolling_summary: str | None
    # produced
    understanding: dict[str, Any]          # validated TurnUnderstanding, as dict
    plan: list[ToolCall]
    tool_results: list[ToolResult]
    question: dict[str, Any] | None
    relaxed: list[str]                      # which soft constraints were dropped, in order
    answer: str                             # streamed text
    item_ids: list[str]
    actions: list[dict[str, Any]]
    # control
    steps: int
    tokens_used: int
    status: str
    finish_reason: str
```

`AgentContext` (LangGraph's `context_schema`) holds the non-serialisable things: the DB session, the LLM router, the tenant config, the pack instance, the event emitter. LangGraph state stays JSON-serialisable so it can be checkpointed and replayed in the playground.

## 9.3 The understanding step — `TurnUnderstanding`

This is the contract that makes the "smart human on a call" behaviour testable. It is produced by one non-streaming call to the fast model, validated into this Pydantic model, and it is the only thing the planner may act on.

```python
class Constraint(BaseModel):
    field: str                      # pack filter field, e.g. "max_price", "landmark"
    op: Literal["eq","in","lt","lte","gt","gte","between","near","exists"]
    value: Any
    hard: bool = True               # hard = never relaxed; soft = may be relaxed
    source: Literal["explicit","inferred","memory","chip"]
    confidence: float = Field(ge=0, le=1)


class ImplicitNeed(BaseModel):
    """A need the user did not say, inferred from context."""
    code: str                       # pack-defined, e.g. "senior_friendly"
    because: str                    # short reason, shown in traces for humans
    translates_to: list[Constraint] = []
    confidence: float = Field(ge=0, le=1)


class Reference(BaseModel):
    """A resolved anaphora: 'something cheaper', 'the second one'."""
    kind: Literal["price_comparison","ordinal","entity","attribute","date"]
    resolves_to: str                # pack field or item id
    from_message_id: str | None
    resolved_value: Any


class ClarifyQuestion(BaseModel):
    """At most one per turn, and only when asking changes the result."""
    question: str
    options: list[str] = Field(default_factory=list, max_length=6)
    slot: str | None = None         # which missing slot this would fill
    chip_context: dict[str, Any] | None = None


class TurnUnderstanding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intents: list[Literal[
        "find_items","get_item_details","check_availability","check_price",
        "compare","book","enquire","request_quote","request_appointment",
        "knowledge_question","greeting","smalltalk","out_of_scope",
        "human_handoff","complaint","feedback",
    ]] = Field(min_length=1, max_length=3)

    entity_types: list[str] = Field(default_factory=list)   # pack entity types
    constraints: list[Constraint] = Field(default_factory=list, max_length=12)
    soft_preferences: list[Constraint] = Field(default_factory=list, max_length=8)
    implicit_needs: list[ImplicitNeed] = Field(default_factory=list, max_length=5)
    references: list[Reference] = Field(default_factory=list, max_length=4)
    missing_slots: list[str] = Field(default_factory=list, max_length=6)
    needs_clarification: bool = False
    clarify: ClarifyQuestion | None = None

    urgency: Literal["low","normal","high"] = "normal"
    emotion: Literal["neutral","curious","frustrated","pleased","upset"] = "neutral"

    language: Literal["en","hi","hinglish","other"] = "en"
    register: Literal["casual","polite","formal"] = "casual"

    out_of_scope: bool = False
    guardrail_flags: list[Literal["injection","medical_advice","price_quote_request",
                                  "abuse","pii_request"]] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    reasoning_summary: str = Field(max_length=300)   # for the trace viewer only, never shown to the user
```

### Rules the engine enforces on this object

- `needs_clarification=True` requires `clarify` to be non-null, and `clarify` must fill a slot in `missing_slots`. If not, clarification is dropped. This kills "clarify to avoid work".
- Clarification requires `confidence < 0.75` **and** an expected material change in results. The engine checks: would the new constraint change the candidate set size by more than 30%? If not, we do not ask.
- `constraints` are validated against the pack's `filter_schema`. An unknown field raises `FilterSchemaViolation`, which triggers one repair call, then a safe fallback to semantic-only search.
- Hard constraints are never relaxed. `relaxed` only ever contains soft ones, and each relaxation is reported in the answer text.
- `language`/`register` come from the model, but the *answer* language is decided by a deterministic post-check: if `language != tenant.default_locale` and the model did not produce text in that language, the engine falls back to `tenant.default_locale` rather than shipping a wrong-language answer.

### Example (tourism, Hinglish)

Input: *"Parents ke saath Golden Pagoda ke paas riverside stay chahiye, 2k se kam, veg prefer"*

```json
{
  "intents": ["find_items"],
  "entity_types": ["stay"],
  "constraints": [
    {"field":"near_landmark","op":"eq","value":"golden-pagoda","hard":true,"source":"explicit","confidence":0.95},
    {"field":"max_price","op":"lte","value":2000,"hard":true,"source":"explicit","confidence":0.93}
  ],
  "soft_preferences": [
    {"field":"tags","op":"in","value":["riverside"],"hard":false,"source":"explicit","confidence":0.9},
    {"field":"tags","op":"in","value":["veg_only"],"hard":false,"source":"inferred","confidence":0.7}
  ],
  "implicit_needs": [
    {"code":"senior_friendly","because":"travelling with parents",
     "translates_to":[{"field":"tags","op":"in","value":["senior_friendly","easy_access"],"hard":false,"source":"inferred","confidence":0.72}],
     "confidence":0.72}
  ],
  "missing_slots": ["check_in_date"],
  "needs_clarification": false,
  "urgency": "normal",
  "emotion": "curious",
  "language": "hinglish",
  "register": "casual",
  "confidence": 0.88,
  "reasoning_summary": "Family of elders, budget cap, landmark anchor; veg is a preference not a requirement."
}
```

`needs_clarification` is `false` even though `check_in_date` is missing, because availability is not live for this tenant: the engine checks `DataSource.supports_live_availability()` before allowing a date question. Asking a question whose answer changes nothing is the failure mode this rule prevents.

## 9.4 The response contract

Generated server-side. The model produces prose; the server produces everything factual.

```python
class PriceInfo(BaseModel):
    state: Literal["live","on_request","unknown","stale"]
    min: Decimal | None = None
    max: Decimal | None = None
    currency: str | None = None
    as_of: datetime | None = None
    display: str          # "From Rs 1,800" | "Price on request" | "Ask for price"


class AvailabilityInfo(BaseModel):
    state: Literal["available","limited","unavailable","unknown"]
    detail: str | None = None
    checked_at: datetime | None = None


class Action(BaseModel):
    kind: Literal["whatsapp","call","email","website","booking","ask_human","view_details"]
    label: str
    href: str | None = None          # built server-side, e.g. wa.me deep link
    item_id: str | None = None
    prefilled_message: str | None = None


class Card(BaseModel):
    card_id: str
    card_type: str                   # pack-declared: "stay","place","doctor","product"
    item_id: str
    title: str
    subtitle: str | None = None
    price: PriceInfo
    availability: AvailabilityInfo
    tags: list[str] = []
    highlight: str | None = None
    actions: list[Action] = []
    match_reasons: list[str] = []    # why we showed this; powers honest explanations
    distance_text: str | None = None


class AssistantResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str                                   # conversational prose, the model's contribution
    cards: list[Card] = []
    chips: list[Chip] = []
    actions: list[Action] = []
    question: ClarifyQuestion | None = None    # at most one
    honesty_note: str | None = None             # "I don't have live prices for this property"
    finish_reason: Literal["answered","asked","no_results","partial","handoff",
                          "out_of_scope","refused","budget_exceeded","degraded"]
    item_ids: list[str] = []                   # IDs only; payloads are attached by the server
```

### Hydration: the anti-hallucination boundary

1. `compose` receives a **compacted render view** of candidate items: id, name, headline, price display string, availability state, up to 4 tags, match reasons. No URLs, no phone numbers, no raw jsonb.
2. The model may only use facts present in that view, and may only emit `item_ids` from the candidate set. Anything else is dropped.
3. After generation, a `verify` pass runs inside `finalize`:
   - any `item_id` not in the candidate set is discarded;
   - the WhatsApp/call `href` and every price display string are (re)built from the database, overwriting anything the model produced;
   - a regex scan flags numeric/URL tokens in `text` that do not appear in the source view. Flagged turns are logged for the eval suite and, if `HONESTY_CHECK_STRICT`, the sentence containing them is dropped.
4. `response_payload` is stored on the `trace` row, so the exact rendered object is reproducible and diffable.

## 9.5 Node contracts

| Node | Input | Output | Failure behaviour |
|---|---|---|---|
| `understand` | message, history, slots, pack schema | `TurnUnderstanding` | 1 repair call, then rule-based fallback (single intent, no constraints, `confidence=0`). Never fails the turn. |
| `plan` | understanding, pack tool list | `plan: list[ToolCall]` | Deterministic: if planning fails, fall back to the pack's default tool for the top intent. |
| `execute` | plan | `tool_results` | Per-tool `error_handler`. Catalog tools fall back to Postgres-only search; knowledge tool returns `[]`; contact tool falls back to tenant config. `asyncio.gather` with a 6 s per-tool timeout. |
| `evaluate` | tool results, understanding | quality verdict, `relaxed` | Pure function, unit-tested exhaustively. No LLM call. |
| `ask` | understanding | one question, or none | If a question was already asked this turn, it is skipped. |
| `compose` | understanding, results, memory | streamed text | Streams. On provider error mid-stream, emits a degraded text built from the results plus contact actions. |
| `finalize` | everything | trace, messages, usage, lead | Always runs (`finally` semantics). Emits `done`. |

## 9.6 Structured output across providers

Groq supports strict JSON schema only on `openai/gpt-oss-20b` / `120b` and never with streaming or tool use. So `understand` does not rely on it:

1. Try provider-native strict schema when the adapter reports support (`supports_strict_json_schema`).
2. Otherwise request JSON and validate with Pydantic.
3. On `ValidationError`, send one repair message containing the validation errors and the original output. Cap at 1 repair.
4. On second failure, use the rule-based fallback understanding and set `degraded=true` on the trace. The turn still answers, using semantic-only search.

`compose` never uses structured output. It streams plain text.

## 9.7 Tool registry

```python
@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]          # JSON Schema, generated from the pack
    required_scopes: tuple[str, ...]
    timeout_s: float
    parallel_safe: bool

class Tool:
    name: str
    async def run(self, ctx: AgentContext, arguments: dict) -> ToolResult: ...
```

Every tool receives `AgentContext`, which already carries `tenant_id`. **There is no argument through which a tool can see another tenant.** Tool arguments are validated against the schema before dispatch; unknown keys are rejected. `get_item` re-checks tenant ownership even though the id came from our own query, because ids are also reachable from cached tool results.

## 9.8 Memory

- **Last-N turns**: 8 messages, from `message` ordered by `seq desc`.
- **Rolling summary**: regenerated when `message_count` crosses a multiple of 8, over the last 16 messages, capped at 400 tokens, stored on `conversation.rolling_summary` with `summary_upto_message_id` so it is incremental and never re-reads everything.
- **Slots**: extracted by `understand`, merged into `conversation.state["slots"]` with a monotonic precedence: explicit > chip > memory > inferred. Slots expire by pack-declared TTL (dates expire; "veg_only" persists).
- **Semantic cache**: key = `sha256(tenant_id | pack_version | prompt_versions | normalized_question | slot_signature)`. Stored in the KV store. Bypassed for tenants flagged `pii_sensitive` (medical). Invalidated by bumping a prompt version.

## 9.9 Prompt assembly

```
[core_behavior.md]        always. Identity, honesty rules, one-question rule, no-invention rule.
[safety.md]               retrieved-content hygiene, injection defence, refusal rules.
[pack/tourism.md]         entity vocabulary, filter fields, relaxation order, action policy.
[tenant/domain_profile]   their business: places, tone, policies, hours, contacts.
[turn_context]            locale, time, channel, current slots, last item ids, location if any.
```

Versioned in `prompt_version`, never edited in place. `trace.prompt_version_ids` records exactly what was used, so a bad answer can be reproduced after three prompt changes. Assembly order is fixed and unit-tested by hashing the concatenation.

## 9.10 Degradation matrix

| Failure | Widget shows |
|---|---|
| Understanding fails twice | Rule-based answer from semantic search, `finish_reason="degraded"` |
| All providers down | Contact actions + prefilled WhatsApp, "our assistant is having trouble, reach <name> on WhatsApp" |
| Catalog search fails | Knowledge-only answer + contact actions |
| Pinecone fails | Postgres-only results, no knowledge citations |
| Redis down | Rate limits bypassed (metric fires), everything else normal |
| Postgres down | HTTP 503 + `Retry-After`; widget shows contact actions |
| Compose fails mid-stream | Partial streamed text is completed by a template that lists the results and offers WhatsApp |

No path in this table produces a raw error to the browser. That is a test, not an aspiration: `tests/security/test_degradation.py` kills each dependency in turn and asserts the response still contains an action.
