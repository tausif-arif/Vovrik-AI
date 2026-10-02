"""LangGraph agent graph — UNDERSTAND → RETRIEVE → EVALUATE → RESPOND.

Changes from the original:
  - understand_node: context-aware prompt; slot state + last question sent to the
    fast model so short answers ("4days", "yes", "cheaper") are resolved correctly.
    Uses the updated UserUnderstanding schema (slot_values, triggered_task,
    refinement_instruction).  Enforces ONE question per turn.
  - retrieve_node: skips retrieval entirely for slot_fill / task_trigger / greet
    intents.  Rewrites the semantic query using slot context and conversation memory
    instead of the raw last message.
  - evaluate_node: sets skip_generate=True when zero results are found AND a
    fallback contact_actions response is warranted.  This ensures the compose LLM
    is NEVER called in the same turn as a fallback.
  - respond_node: now builds structured rich blocks (chips, stepper, cards,
    itinerary, summary_confirm) validated by Pydantic.  The LLM picks item IDs
    from what the retrieve step found; the server hydrates the details.

Graph topology is unchanged:
  START → understand → [retrieve | respond] → evaluate → respond → END
"""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, START, END

from app.agent.state import AgentState, UserUnderstanding, Intent, MemorySummary
from app.agent.task_flows import (
    get_task_flows,
    next_missing_slot,
    task_for_trigger,
)
from app.agent.tools import (
    search_catalog,
    get_item,
    search_knowledge,
    get_contact,
    check_availability,
)
from app.llm.router import LLMRouter
from app.llm.base import Message

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _last_human_text(state: AgentState) -> str:
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            return msg.content
    return ""


def _history_text(state: AgentState, max_turns: int = 6) -> str:
    """Render the last N messages as a readable transcript for the understand prompt."""
    lines: list[str] = []
    messages = state["messages"][-max_turns * 2:]
    for msg in messages:
        if isinstance(msg, HumanMessage):
            lines.append(f"User: {msg.content}")
        elif isinstance(msg, AIMessage):
            lines.append(f"Assistant: {msg.content}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# understand_node
# ---------------------------------------------------------------------------

async def understand_node(state: AgentState, config: RunnableConfig) -> dict:
    """Context-aware understanding step.

    Receives: recent history, the last question the agent asked, the current slot
    state, and the active task.  Short answers like "4days", "yes", "cheaper", or
    "the second one" are resolved against that context.

    Returns a UserUnderstanding with:
      - intent.primary_intent  (slot_fill / task_trigger / search_catalog / …)
      - intent.slot_values     (extracted slot name → value pairs)
      - missing_info           (AT MOST ONE item)
      - language               (mirrors the user's language/register)
    """
    llm: LLMRouter = config["configurable"]["llm"]
    tenant_config = state.get("tenant_config", {})
    business_name = tenant_config.get("persona_name", tenant_config.get("business_name", "our business"))

    active_task = state.get("active_task")
    slot_state = state.get("slot_state") or {}
    last_question = state.get("last_question") or ""
    last_slot_asked = state.get("last_slot_asked") or ""
    last_user_msg = _last_human_text(state)
    history = _history_text(state)

    # Build a summary of what slots are already filled so the model doesn't re-ask
    slot_summary = ""
    if active_task and slot_state:
        filled = ", ".join(f"{k}={v!r}" for k, v in slot_state.items())
        slot_summary = f"\nAlready collected for task '{active_task}': {filled}"

    task_context = ""
    if active_task:
        task_context = f"\nActive task: {active_task}"
    if last_question:
        task_context += f"\nThe agent's last question was: \"{last_question}\""
    if last_slot_asked:
        task_context += f"\nThat question was asking for slot: '{last_slot_asked}'"

    schema_json = json.dumps(UserUnderstanding.model_json_schema(), indent=2)

    system_prompt = f"""\
You are the UNDERSTAND module for {business_name}.
Your job: parse the user's latest message given the conversation context, and return structured JSON.

{task_context}{slot_summary}

CONVERSATION HISTORY (most recent last):
{history}

CRITICAL RULES:
1. If the agent's last question asked for a specific slot (e.g. "how many days?") and the user's
   reply is a short answer ("4days", "4 din", "tin din", "four"), set:
   - intent.primary_intent = "slot_fill"
   - intent.slot_values = {{ "{last_slot_asked or 'the_slot'}": <parsed value> }}
   - needs_tools = false
   - missing_info = []

2. If the user tapped or typed a task trigger ("Plan my visit", "Find a place to stay"):
   - intent.primary_intent = "task_trigger"
   - intent.triggered_task = the matching task id ("plan_visit", "find_stay", …)
   - needs_tools = false

3. If the user says "more adventure", "slower pace", "cheaper", "the second one":
   - intent.primary_intent = "refine"
   - intent.refinement_instruction = their instruction in plain English
   - needs_tools = false

4. missing_info MUST contain AT MOST ONE item — the single most critical gap.
   If we can search with what we have, leave missing_info empty.

5. Reply language detection: detect whether the user is writing in English, Hindi, or
   Hinglish (Hindi+English mix). Set language = "en" | "hi" | "hinglish".

6. For slot_fill, parse numbers from words: "tin din" → 3, "4days" → 4, "do hafte" → 14.
   Normalise multi-select interests: "nature aur culture" → ["nature", "culture"].

JSON schema to match:
{schema_json}

Return ONLY valid JSON, no prose.
"""

    internal_messages = [Message(role="system", content=system_prompt)]
    # Also pass the last user message explicitly so the model focuses on it
    internal_messages.append(Message(role="user", content=last_user_msg))

    try:
        result = await llm.complete(
            messages=internal_messages,
            tier="fast",
            purpose="understand",
            json_mode=True,
        )
        data = result.json()
        response = UserUnderstanding.model_validate(data)
    except Exception:
        # Safe fallback: treat as free-chat search
        response = UserUnderstanding(
            intent=Intent(
                primary_intent="ask_knowledge",
                slot_values={},
            ),
            needs_tools=True,
        )

    # Merge extracted slot values into state slot_state
    memory = state.get("memory") or MemorySummary()
    new_slot_state = dict(slot_state)

    if response.intent.slot_values:
        new_slot_state.update(response.intent.slot_values)
        memory.extracted_slots.update(response.intent.slot_values)

    # If a task was triggered and none is active yet, start it
    new_active_task = active_task
    if response.intent.primary_intent == "task_trigger" and response.intent.triggered_task:
        new_active_task = response.intent.triggered_task
        if new_active_task != active_task:
            # Reset slot state when starting a new task
            new_slot_state = {}

    # Also detect task triggers from chip labels that the LLM may have classified as greet/search
    if not new_active_task:
        detected = task_for_trigger(last_user_msg, tenant_config)
        if detected:
            new_active_task = detected
            new_slot_state = {}
            response.intent.primary_intent = "task_trigger"
            response.intent.triggered_task = detected
            response.needs_tools = False

    return {
        "understanding": response,
        "memory": memory,
        "active_task": new_active_task,
        "slot_state": new_slot_state,
        "steps_this_turn": state.get("steps_this_turn", 0) + 1,
    }


# ---------------------------------------------------------------------------
# retrieve_node
# ---------------------------------------------------------------------------

async def retrieve_node(state: AgentState, config: RunnableConfig) -> dict:
    """Execute tools based on the understanding.

    Skipped entirely for slot_fill / task_trigger / greet / refine intents.
    The semantic query is built from slot state + soft preferences, not from the
    raw last message, so "4days" is never passed to search_knowledge.
    """
    understanding = state.get("understanding")
    if not understanding:
        return {"tool_results": []}

    intent = understanding.intent.primary_intent

    # These intents never need retrieval
    if intent in ("slot_fill", "task_trigger", "greet", "off_topic", "refine"):
        return {"tool_results": [], "steps_this_turn": state.get("steps_this_turn", 0) + 1}

    if not understanding.needs_tools:
        return {"tool_results": [], "steps_this_turn": state.get("steps_this_turn", 0) + 1}

    results = []
    slot_state = state.get("slot_state") or {}
    active_task = state.get("active_task")

    if intent == "search_catalog":
        # Rewrite the semantic query using all available context, not the raw message
        query_parts: list[str] = []
        if understanding.soft_preferences:
            query_parts.extend(understanding.soft_preferences)
        if understanding.implicit_needs:
            query_parts.extend(understanding.implicit_needs)

        # Pull interests from slot_state for plan_visit task
        interests = slot_state.get("interests", [])
        if isinstance(interests, list):
            query_parts.extend(interests)
        elif isinstance(interests, str):
            query_parts.append(interests)

        # Pull any named entity from the original user message (not a pure number)
        last_msg = _last_human_text(state)
        # Only add words that are not pure slot answers (avoid "4days" etc.)
        meaningful = [w for w in last_msg.split() if len(w) > 3 and not re.match(r'^\d', w)]
        query_parts.extend(meaningful[:3])

        semantic_query = " ".join(dict.fromkeys(query_parts))  # deduplicated

        res = await search_catalog(
            entity_type=understanding.intent.entity_type,
            filters=understanding.hard_constraints,
            semantic_query=semantic_query or last_msg,
            config=config,
        )
        results.append({"tool": "search_catalog", "result": res})

    elif intent == "ask_knowledge":
        # Rewrite the query using conversation context, not the raw last message
        query_parts = []
        if active_task:
            query_parts.append(active_task.replace("_", " "))
        # Use soft preferences and the last message, but strip pure numbers/slot values
        last_msg = _last_human_text(state)
        meaningful_words = [
            w for w in last_msg.split()
            if len(w) > 2 and not re.match(r'^\d+\s*d(in|ays?)?$', w, re.I)
        ]
        query_parts.extend(meaningful_words[:8])
        query = " ".join(query_parts) or last_msg

        res = await search_knowledge(query, config)
        results.append({"tool": "search_knowledge", "result": res})

    elif intent == "contact":
        res = await get_contact(None, config)
        results.append({"tool": "get_contact", "result": res})

    return {
        "tool_results": state.get("tool_results", []) + results,
        "steps_this_turn": state.get("steps_this_turn", 0) + 1,
    }


# ---------------------------------------------------------------------------
# evaluate_node
# ---------------------------------------------------------------------------

async def evaluate_node(state: AgentState, config: RunnableConfig) -> dict:
    """Evaluate retrieval quality and decide if we need a fallback.

    CRITICAL: if we set skip_generate=True here, the stream generator MUST NOT
    call the compose LLM in this turn.  Fallback and generation must never
    co-exist in one SSE stream.
    """
    tool_results = state.get("tool_results", [])
    zero_streak = state.get("zero_results_streak", 0)
    contact_actions = state.get("contact_actions", [])
    understanding = state.get("understanding")

    # Count zero-result searches (not zero-result slot fills or knowledge lookups
    # that returned meaningful context)
    for tr in tool_results:
        if tr["tool"] == "search_catalog" and not tr["result"]:
            zero_streak += 1
        if tr["tool"] == "search_knowledge" and "No relevant knowledge" in str(tr.get("result", "")):
            zero_streak += 1

    # Inject contact actions when there is a wall or explicit contact request
    if zero_streak > 0 or any(tr["tool"] == "get_contact" for tr in tool_results):
        tenant_config = state.get("tenant_config", {})
        contact_actions = tenant_config.get("contact_actions", tenant_config.get("actions", []))
        if not contact_actions:
            contact_actions = [
                {"id": "whatsapp", "kind": "link", "label": "WhatsApp us",
                 "value": "https://wa.me/919876543210"},
                {"id": "call", "kind": "phone", "label": "Call us", "value": "+91-9876543210"},
            ]

    # skip_generate is True ONLY when:
    #   - We have zero results from a catalog/knowledge search (not a slot fill)
    #   - AND there is no partial content to fall back on
    # It is NEVER True for slot_fill, task_trigger, greet, or refine intents.
    intent = understanding.intent.primary_intent if understanding else None
    skip = (
        zero_streak > 0
        and not tool_results  # no results AT ALL (pure zero)
        and intent not in ("slot_fill", "task_trigger", "greet", "refine", None)
    )
    # More precisely: if we searched and got nothing, that's a fallback.
    # If we searched and got *something*, compose can work with it.
    has_catalog_results = any(
        tr["tool"] == "search_catalog" and tr["result"]
        for tr in tool_results
    )
    has_knowledge_results = any(
        tr["tool"] == "search_knowledge"
        and "No relevant knowledge" not in str(tr.get("result", ""))
        for tr in tool_results
    )
    skip = (
        zero_streak > 0
        and not has_catalog_results
        and not has_knowledge_results
        and intent not in ("slot_fill", "task_trigger", "greet", "refine", None)
    )

    return {
        "zero_results_streak": zero_streak,
        "contact_actions": contact_actions,
        "skip_generate": skip,
        "steps_this_turn": state.get("steps_this_turn", 0) + 1,
    }


# ---------------------------------------------------------------------------
# respond_node
# ---------------------------------------------------------------------------

async def respond_node(state: AgentState, config: RunnableConfig) -> dict:
    """Build rich response blocks.

    The respond_node determines WHICH block types to produce based on the current
    state, and sets them on state["blocks"].  The stream generator in widget_v2.py
    reads these blocks and emits them as SSE events WITHOUT calling the compose
    LLM again — the blocks are the response.

    Block types (validated by widget_v2.py before sending):
      - text          : plain prose
      - chips         : quick-reply chips (single or multi-select)
      - stepper       : numeric input (days, guests)
      - cards         : up to 3 hydrated catalog items
      - itinerary     : day-by-day plan with real item IDs
      - summary_confirm: "Here is what I understood: …"
      - contact_actions: fallback contact buttons

    If skip_generate is True, only a contact_actions block is produced and the LLM
    is not called.  This is the ONLY path that produces a contact_actions block —
    preventing the double-emit bug.
    """
    llm: LLMRouter = config["configurable"]["llm"]
    tenant_config = state.get("tenant_config", {})
    understanding = state.get("understanding")
    active_task = state.get("active_task")
    slot_state = state.get("slot_state") or {}
    skip = state.get("skip_generate", False)
    tool_results = state.get("tool_results", [])
    contact_actions = state.get("contact_actions", [])

    # ── Path 1: fallback-only (zero results, honesty required) ─────────────
    if skip:
        blocks = [
            {
                "type": "text",
                "content": (
                    "I looked through our listings but couldn't find an exact match. "
                    "Here's how you can reach us directly and we'll sort it out:"
                ),
            },
            {
                "type": "contact_actions",
                "actions": contact_actions,
            },
        ]
        return {"blocks": blocks, "final_response": None}

    # ── Path 2: task_trigger — start the task, ask first missing slot ──────
    if understanding and understanding.intent.primary_intent == "task_trigger" and active_task:
        task_flows = get_task_flows(tenant_config)
        task = task_flows.get(active_task, {})
        missing = next_missing_slot(active_task, slot_state, tenant_config)

        if missing:
            slot_name, slot_def = missing
            blocks: list[dict[str, Any]] = []

            question = slot_def.get("question", f"What is your {slot_name}?")
            blocks.append({"type": "text", "content": question})

            slot_type = slot_def.get("type", "text")
            if slot_type == "multi_select" and slot_def.get("chip_options"):
                blocks.append({
                    "type": "chips",
                    "mode": "multi",
                    "slot": slot_name,
                    "options": [
                        {"id": opt.lower().replace(" ", "_").replace("&", "and"), "label": opt}
                        for opt in slot_def["chip_options"]
                    ],
                })
            elif slot_type in ("single_select",) and slot_def.get("chip_options"):
                blocks.append({
                    "type": "chips",
                    "mode": "single",
                    "slot": slot_name,
                    "options": [
                        {"id": opt.lower().replace(" ", "_").replace("&", "and"), "label": opt}
                        for opt in slot_def["chip_options"]
                    ],
                })
            elif slot_type == "number":
                blocks.append({
                    "type": "stepper",
                    "slot": slot_name,
                    "label": slot_def.get("display_name", slot_name),
                    "min": slot_def.get("min", 1),
                    "max": slot_def.get("max", 30),
                    "default": slot_def.get("default", 1),
                })
            elif slot_type == "date_range":
                blocks.append({"type": "date_range", "slot": slot_name})

            return {
                "blocks": blocks,
                "last_question": question,
                "last_slot_asked": slot_name,
                "final_response": None,
            }
        # All required slots filled — fall through to compose the result

    # ── Path 3: slot_fill — update slots, ask next or produce result ────────
    if understanding and understanding.intent.primary_intent == "slot_fill" and active_task:
        missing = next_missing_slot(active_task, slot_state, tenant_config)

        if missing:
            # Still need more slots — ask the next one
            slot_name, slot_def = missing
            question = slot_def.get("question", f"What is your {slot_name}?")
            blocks = []
            blocks.append({"type": "text", "content": question})
            slot_type = slot_def.get("type", "text")
            if slot_type == "multi_select" and slot_def.get("chip_options"):
                blocks.append({
                    "type": "chips",
                    "mode": "multi",
                    "slot": slot_name,
                    "options": [
                        {"id": opt.lower().replace(" ", "_").replace("&", "and"), "label": opt}
                        for opt in slot_def["chip_options"]
                    ],
                })
            elif slot_type == "number":
                blocks.append({
                    "type": "stepper",
                    "slot": slot_name,
                    "label": slot_def.get("display_name", slot_name),
                    "min": slot_def.get("min", 1),
                    "max": slot_def.get("max", 30),
                    "default": slot_def.get("default", 1),
                })
            return {
                "blocks": blocks,
                "last_question": question,
                "last_slot_asked": slot_name,
                "final_response": None,
            }
        # All required slots filled — fall through to compose the result

    # ── Path 4: compose the actual result via LLM ───────────────────────────
    persona_name = tenant_config.get("persona_name", "Guide")
    language = (understanding.language if understanding else "en") or "en"

    language_instruction = {
        "hi": "Reply ONLY in Hindi.",
        "hinglish": "Reply in Hinglish (natural Hindi-English mix, as the user wrote).",
    }.get(language, "Reply in English.")

    # Build context
    context_parts: list[str] = []
    catalog_items: list[dict[str, Any]] = []
    for tr in tool_results:
        if tr["tool"] == "search_catalog" and tr["result"]:
            catalog_items = tr["result"][:3]  # max 3
            context_parts.append(
                "CATALOG ITEMS (use these IDs, do not invent new ones):\n"
                + json.dumps(catalog_items, indent=2)
            )
        elif tr["tool"] == "search_knowledge" and tr["result"]:
            context_parts.append(f"KNOWLEDGE:\n{tr['result']}")

    # Slot summary for the LLM
    slot_summary = ""
    if slot_state:
        slot_summary = "\nCollected from user: " + ", ".join(
            f"{k}={v!r}" for k, v in slot_state.items()
        )

    task_instruction = ""
    if active_task == "plan_visit" and _all_required_filled(active_task, slot_state, tenant_config):
        days = slot_state.get("days", 3)
        interests = slot_state.get("interests", [])
        task_instruction = f"""
The user wants a {days}-day visit plan focused on: {', '.join(interests) if isinstance(interests, list) else interests}.
Build a day-by-day itinerary using ONLY items from the CATALOG ITEMS list above.
For each catalog item you include, use its exact "id" field.
Format your response as JSON with this structure:
{{
  "summary": "one-sentence summary of the plan",
  "days": [
    {{
      "day": 1,
      "title": "Day 1 title",
      "items": [
        {{"id": "<exact catalog item id>", "time": "morning|afternoon|evening", "reason": "one-line reason"}}
      ]
    }}
  ],
  "refinement_chips": ["More adventure", "Slower pace", "Add a stay"]
}}
If you do not have enough catalog items for all days, be honest about what is available and
suggest contacting us for more options. NEVER invent item names or IDs not in the list.
"""
    elif catalog_items:
        task_instruction = """
Return your answer as JSON:
{
  "prose": "conversational answer (1-3 sentences)",
  "cards": ["<id1>", "<id2>"],
  "chips": ["quick reply 1", "quick reply 2", "quick reply 3"]
}
Use only the exact "id" values from CATALOG ITEMS. Do not invent new IDs.
"""
    else:
        task_instruction = """
Return your answer as JSON:
{
  "prose": "conversational answer in 2-3 sentences",
  "chips": ["quick reply 1", "quick reply 2"]
}
"""

    sys_prompt = f"""\
You are {persona_name} — the AI guide for {tenant_config.get('business_name', 'this business')}.
{language_instruction}

RULES:
- NEVER invent facts, prices, phone numbers, or item names not in the context below.
- If you don't know a price, say "Price on request".
- Be warm, concise, and conversational.
- Do NOT re-greet (no "Namaste", "Hello" at the start).
- Match the user's register (formal/casual).
- Ask AT MOST ONE question. If asking, make it the very last sentence.
{slot_summary}

{chr(10).join(context_parts) if context_parts else "No catalog context available for this query."}

{task_instruction}
"""
    messages_for_llm: list[Message] = [Message(role="system", content=sys_prompt)]
    for msg in state["messages"][-8:]:
        if isinstance(msg, HumanMessage):
            messages_for_llm.append(Message(role="user", content=msg.content))
        elif isinstance(msg, AIMessage):
            messages_for_llm.append(Message(role="assistant", content=msg.content))

    try:
        result = await llm.complete(
            messages=messages_for_llm,
            tier="strong",
            purpose="compose",
            json_mode=True,
            max_tokens=1200,
        )
        raw = result.json()
    except Exception:
        raw = {"prose": "I'm having a little trouble right now. Please try again or contact us."}

    # Convert LLM JSON output to rich blocks
    blocks = _json_to_blocks(raw, catalog_items, contact_actions, active_task)

    # Build a plain-text version for storage
    prose = raw.get("prose") or raw.get("summary") or ""

    return {
        "blocks": blocks,
        "final_response": prose,
        "last_question": None,
        "last_slot_asked": None,
    }


# ---------------------------------------------------------------------------
# Helpers for respond_node
# ---------------------------------------------------------------------------

def _all_required_filled(
    task_id: str, slot_state: dict[str, Any], tenant_config: dict[str, Any]
) -> bool:
    """True when all required slots for the task are filled."""
    from app.agent.task_flows import get_task_flows, next_missing_slot
    return next_missing_slot(task_id, slot_state, tenant_config) is None


def _json_to_blocks(
    raw: dict[str, Any],
    catalog_items: list[dict[str, Any]],
    contact_actions: list[dict[str, Any]],
    active_task: str | None,
) -> list[dict[str, Any]]:
    """Convert the LLM's JSON output to a validated list of rich blocks."""
    blocks: list[dict[str, Any]] = []

    # Itinerary response (plan_visit)
    if "days" in raw and isinstance(raw["days"], list):
        summary = raw.get("summary", "")
        if summary:
            blocks.append({"type": "summary_confirm", "content": summary})
        blocks.append({
            "type": "itinerary",
            "days": raw["days"],
        })
        refinement = raw.get("refinement_chips", [])
        if refinement:
            blocks.append({
                "type": "chips",
                "mode": "single",
                "slot": "refinement",
                "options": [
                    {"id": c.lower().replace(" ", "_"), "label": c}
                    for c in refinement
                ],
            })
        return blocks

    # Card + prose response
    prose = raw.get("prose", "")
    if prose:
        blocks.append({"type": "text", "content": prose})

    if raw.get("cards"):
        item_id_set = {item["id"] for item in catalog_items}
        valid_ids = [iid for iid in raw["cards"] if iid in item_id_set]
        if valid_ids:
            blocks.append({"type": "cards", "item_ids": valid_ids})

    chips = raw.get("chips", [])
    if chips:
        blocks.append({
            "type": "chips",
            "mode": "single",
            "slot": "quick_reply",
            "options": [
                {"id": c.lower().replace(" ", "_"), "label": c}
                for c in chips
            ],
        })

    return blocks


# ---------------------------------------------------------------------------
# Edges
# ---------------------------------------------------------------------------

def should_retrieve(state: AgentState) -> Literal["retrieve", "respond"]:
    und = state.get("understanding")
    if und and und.needs_tools:
        return "retrieve"
    return "respond"


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------

workflow = StateGraph(AgentState)

workflow.add_node("understand", understand_node)
workflow.add_node("retrieve", retrieve_node)
workflow.add_node("evaluate", evaluate_node)
workflow.add_node("respond", respond_node)

workflow.add_edge(START, "understand")
workflow.add_conditional_edges("understand", should_retrieve)
workflow.add_edge("retrieve", "evaluate")
workflow.add_edge("evaluate", "respond")
workflow.add_edge("respond", END)

graph = workflow.compile()
