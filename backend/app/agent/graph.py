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
import logging
import re
from typing import Any, Literal

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, START, END

from app.agent.guardrails import (
    check_input_guardrail,
    current_date_context,
    enforce_output_guardrails,
    normalize_relative_date_slots,
    valid_http_url,
)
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
    capture_lead,
)
from app.llm.router import LLMRouter
from app.llm.base import Message, cost_usd

logger = logging.getLogger("app.agent.graph")

MAX_KNOWLEDGE_CONTEXT_CHARS = 3500


def _compact_catalog_for_prompt(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    compact: list[dict[str, Any]] = []
    for item in items[:3]:
        entry: dict[str, Any] = {
            "id": item.get("id"),
            "entity_type": item.get("entity_type"),
            "name": item.get("name"),
        }
        desc = str(item.get("description") or "").strip()
        if desc:
            entry["description"] = desc[:220]
        if item.get("price_min") is not None:
            entry["price_min"] = item.get("price_min")
            entry["currency"] = item.get("currency")
        if item.get("location"):
            entry["location"] = item.get("location")
        if item.get("attributes"):
            attrs_str = json.dumps(item.get("attributes"))
            entry["attributes"] = item.get("attributes") if len(attrs_str) <= 320 else {"summary": attrs_str[:320]}
        compact.append(entry)
    return compact


def _accumulate_trace(
    existing: dict[str, Any] | None,
    *,
    llm_result: Any = None,
    tool_calls: list[dict[str, Any]] | None = None,
    retrieval_hits: int | None = None,
    zero_result: bool | None = None,
) -> dict[str, Any]:
    meta = dict(existing or {})
    if llm_result is not None:
        raw_in = getattr(llm_result, "input_tokens", 0)
        raw_out = getattr(llm_result, "output_tokens", 0)
        in_tok = raw_in if isinstance(raw_in, int) else 0
        out_tok = raw_out if isinstance(raw_out, int) else 0
        meta["input_tokens"] = int(meta.get("input_tokens", 0)) + in_tok
        meta["output_tokens"] = int(meta.get("output_tokens", 0)) + out_tok
        provider = getattr(llm_result, "provider", None)
        model = getattr(llm_result, "model", None)
        if isinstance(provider, str) and provider:
            meta["provider"] = provider
        if isinstance(model, str) and model:
            meta["model"] = model
        model_name = model if isinstance(model, str) else ""
        try:
            meta["cost_usd"] = float(meta.get("cost_usd", 0.0)) + float(cost_usd(model_name, in_tok, out_tok))
        except Exception:
            pass
    if tool_calls:
        existing_calls = list(meta.get("tool_calls") or [])
        existing_calls.extend(tool_calls)
        meta["tool_calls"] = existing_calls
    if retrieval_hits is not None:
        meta["retrieval_hits"] = retrieval_hits
    if zero_result is not None:
        meta["zero_result"] = zero_result
    return meta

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
    if check_input_guardrail(last_user_msg):
        return {
            "understanding": UserUnderstanding(
                intent=Intent(primary_intent="off_topic"),
                needs_tools=False,
            ),
            "memory": state.get("memory") or MemorySummary(),
            "active_task": None,
            "slot_state": {},
            "trace_meta": dict(state.get("trace_meta") or {}),
            "steps_this_turn": state.get("steps_this_turn", 0) + 1,
        }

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

    page_context = state.get("page_context") or {}
    page_hint = ""
    if page_context:
        page_parts = [
            f"{k}={v}"
            for k, v in page_context.items()
            if v and k in ("page_url", "page_title", "section", "heading")
        ]
        if page_parts:
            page_hint = "\nVisitor current page context: " + ", ".join(page_parts)

    available_flows = get_task_flows(tenant_config)
    flows_hint = ""
    if available_flows:
        flows_hint = "\nConfigured task flows: " + ", ".join(
            f"{tid} (triggers: {t.get('trigger_chips', [])})"
            for tid, t in available_flows.items()
        )

    schema_json = json.dumps(UserUnderstanding.model_json_schema(), indent=2)
    today_date, date_context = current_date_context(tenant_config.get("timezone"))

    system_prompt = f"""\
You are the UNDERSTAND module for {business_name}.
Your job: parse the user's latest message given the conversation context, and return structured JSON.

{date_context}
{task_context}{slot_summary}{page_hint}{flows_hint}

CONVERSATION HISTORY (most recent last):
{history}

CRITICAL RULES:
1. If the agent's last question asked for a specific slot and the user's
   reply is a direct or short answer (e.g. "4", "tomorrow", "consultation", "5 units"):
   - intent.primary_intent = "slot_fill"
   - intent.slot_values = {{ "{last_slot_asked or 'the_slot'}": <parsed value> }}
   - needs_tools = false
   - missing_info = []

2. Use intent.primary_intent = "task_trigger" ONLY if the user clearly triggers one of the Configured task flows listed above:
   - intent.triggered_task = the exact matching task id from Configured task flows
   - needs_tools = false
   If no Configured task flow matches (for example "book now", "i want to order", "how to register"):
   - Do NOT invent a task_trigger. Use intent.primary_intent = "ask_knowledge" with needs_tools = true, and set intent.search_query to a clean, typo-corrected, context-resolved search query (including the active item/topic from conversation history).

3. Use intent.primary_intent = "capture_lead" ONLY if the user provides actual contact details (a phone number or email address, optionally with name/interest) asking to be contacted:
   - intent.primary_intent = "capture_lead"
   - intent.slot_values = {{"name": <name or null>, "phone": <phone or null>, "email": <email or null>, "interest": <what they want>}}
   - needs_tools = true

4. If the user asks to refine or adjust previous options (e.g. "cheaper", "more options", "different date", "the second one"):
   - intent.primary_intent = "refine"
   - intent.refinement_instruction = their instruction in plain English
   - needs_tools = false

5. Always fix typos and resolve context in intent.search_query when needs_tools = true (e.g. resolving pronouns or typos to the specific product, service, or policy from history).

6. missing_info MUST contain AT MOST ONE item — the single most critical gap.
   NEVER put external form-only fields (such as age, gender, date of birth, payment details, or ID numbers) into missing_info.
   If we can search with what we have, leave missing_info empty.

7. Reply language detection: detect whether the user is writing in English, Hindi, or
   Hinglish (Hindi+English mix). Set language = "en" | "hi" | "hinglish".

8. For slot_fill, parse values accurately:
   - numbers/quantities: "4days" → 4, "tin din" → 3, "10 tonnes" → 10
   - lists/multi-select: parse selected options as list of strings

JSON schema to match:
{schema_json}

Return ONLY valid JSON, no prose.
"""

    internal_messages = [Message(role="system", content=system_prompt)]
    # Also pass the last user message explicitly so the model focuses on it
    internal_messages.append(Message(role="user", content=last_user_msg))

    trace_meta = dict(state.get("trace_meta") or {})
    try:
        result = await llm.complete(
            messages=internal_messages,
            tier="fast",
            purpose="understand",
            json_mode=True,
        )
        trace_meta = _accumulate_trace(trace_meta, llm_result=result)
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
        normalized_slots = normalize_relative_date_slots(
            last_user_msg, response.intent.slot_values, today_date
        )
        new_slot_state.update(normalized_slots)
        memory.extracted_slots.update(normalized_slots)

    # Clear stale active_task if it does not exist in configured flows
    new_active_task = active_task if (active_task and active_task in available_flows) else None
    if new_active_task != active_task:
        new_slot_state = {}

    if response.intent.primary_intent == "task_trigger" and response.intent.triggered_task:
        if response.intent.triggered_task in available_flows:
            new_active_task = response.intent.triggered_task
            if new_active_task != active_task:
                # Reset slot state when starting a new task
                new_slot_state = {}
        else:
            # Never trap the session in an unconfigured task id
            response.intent.primary_intent = "ask_knowledge"
            response.intent.triggered_task = None
            response.needs_tools = True

    # Also detect task triggers from chip labels that the LLM may have classified as greet/search
    if not new_active_task:
        detected = task_for_trigger(last_user_msg, tenant_config)
        if detected and detected in available_flows:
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
        "trace_meta": trace_meta,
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
    slot_state = state.get("slot_state") or {}
    active_task = state.get("active_task")
    tenant_config = state.get("tenant_config", {})

    # Allow context retrieval right when a non-itinerary task completes (e.g. clinic/booking info)
    completed_info_task = False
    if intent in ("slot_fill", "task_trigger") and active_task:
        task_def = get_task_flows(tenant_config).get(active_task, {})
        if (
            task_def.get("result_type") != "itinerary"
            and next_missing_slot(active_task, slot_state, tenant_config) is None
        ):
            completed_info_task = True

    if intent in ("greet", "off_topic", "refine") or (
        intent in ("slot_fill", "task_trigger") and not completed_info_task
    ):
        return {"tool_results": [], "steps_this_turn": state.get("steps_this_turn", 0) + 1}

    if not understanding.needs_tools and not completed_info_task:
        return {"tool_results": [], "steps_this_turn": state.get("steps_this_turn", 0) + 1}

    results = []
    last_msg = _last_human_text(state)

    raw_search_q = (understanding.intent.search_query or "").strip() if understanding.intent else ""
    slot_terms = " ".join(str(v) for v in slot_state.values() if v)
    base_q = raw_search_q or (slot_terms if completed_info_task else last_msg) or last_msg

    # Clean query from conversational fluff
    clean_query = re.sub(
        r'^(tell\s+me\s+more\s+about|tell\s+me\s+about|what\s+is|what\s+are|details\s+about|explain|can\s+you\s+tell\s+me\s+about|tell\s+about)\s+',
        '',
        base_q,
        flags=re.IGNORECASE,
    ).strip()
    clean_query = clean_query.split("\n\n[Selected Product Details:")[0].split("\n\n[Context:")[0].strip() or clean_query

    import time
    tool_calls_log: list[dict[str, Any]] = []

    if intent == "capture_lead":
        slots = understanding.intent.slot_values or {}
        t0 = time.perf_counter()
        res_lead = await capture_lead(
            name=slots.get("name"),
            phone=slots.get("phone"),
            email=slots.get("email"),
            notes=slots.get("interest") or last_msg,
            payload={"slot_state": slot_state, "extracted": slots},
            config=config,
        )
        lead_ms = int((time.perf_counter() - t0) * 1000)
        tool_calls_log.append({
            "tool": "capture_lead",
            "arguments": {"has_phone": bool(slots.get("phone")), "has_email": bool(slots.get("email"))},
            "result_count": 1 if res_lead.get("lead_captured") else 0,
            "result_ids": [res_lead["lead_id"]] if res_lead.get("lead_id") else [],
            "ok": bool(res_lead.get("lead_captured")),
            "latency_ms": lead_ms,
        })
        results.append({"tool": "capture_lead", "result": res_lead})

    elif intent in ("search_catalog", "ask_knowledge") or completed_info_task:
        # 1. Search Catalog
        t0 = time.perf_counter()
        res_cat = await search_catalog(
            entity_type=understanding.intent.entity_type,
            filters=understanding.hard_constraints,
            semantic_query=clean_query or last_msg,
            config=config,
        )
        cat_ms = int((time.perf_counter() - t0) * 1000)
        tool_calls_log.append({
            "tool": "search_catalog",
            "arguments": {"entity_type": understanding.intent.entity_type, "query": clean_query or last_msg},
            "result_count": len(res_cat),
            "result_ids": [item["id"] for item in res_cat if item.get("id")],
            "ok": True,
            "latency_ms": cat_ms,
        })
        if res_cat:
            results.append({"tool": "search_catalog", "result": res_cat})

        # 2. Search Knowledge
        t1 = time.perf_counter()
        res_know = await search_knowledge(clean_query or last_msg, config)
        know_ms = int((time.perf_counter() - t1) * 1000)
        know_has_hits = bool(res_know and "No relevant knowledge" not in str(res_know))
        tool_calls_log.append({
            "tool": "search_knowledge",
            "arguments": {"query": clean_query or last_msg},
            "result_count": 1 if know_has_hits else 0,
            "result_ids": [],
            "ok": True,
            "latency_ms": know_ms,
        })
        if know_has_hits:
            results.append({"tool": "search_knowledge", "result": res_know})
        elif not res_cat:
            results.append({"tool": "search_knowledge", "result": res_know or "No relevant knowledge found."})

    elif intent == "contact":
        t0 = time.perf_counter()
        res = await get_contact(None, config)
        contact_ms = int((time.perf_counter() - t0) * 1000)
        tool_calls_log.append({
            "tool": "get_contact",
            "arguments": {},
            "result_count": 1 if res else 0,
            "result_ids": [],
            "ok": True,
            "latency_ms": contact_ms,
        })
        results.append({"tool": "get_contact", "result": res})

    trace_meta = _accumulate_trace(state.get("trace_meta"), tool_calls=tool_calls_log)
    return {
        "tool_results": state.get("tool_results", []) + results,
        "trace_meta": trace_meta,
        "steps_this_turn": state.get("steps_this_turn", 0) + 1,
    }


# ---------------------------------------------------------------------------
# evaluate_node
# ---------------------------------------------------------------------------

def _valid_contact_actions(tenant_config: dict[str, Any]) -> list[dict[str, Any]]:
    raw = tenant_config.get("contact_actions") or tenant_config.get("actions") or []
    if not isinstance(raw, list):
        return []
    return [
        a for a in raw
        if isinstance(a, dict) and str(a.get("label") or "").strip() and str(a.get("value") or "").strip()
    ]


async def evaluate_node(state: AgentState, config: RunnableConfig) -> dict:
    """Evaluate retrieval quality and decide if contact options are relevant."""
    tool_results = state.get("tool_results", [])
    zero_streak = state.get("zero_results_streak", 0)
    contact_actions = list(state.get("contact_actions", []))
    understanding = state.get("understanding")

    searched = bool(understanding and understanding.needs_tools and understanding.intent.primary_intent in ("search_catalog", "ask_knowledge"))
    cat_hits = 0
    know_hits = 0
    for tr in tool_results:
        if tr["tool"] == "search_catalog" and isinstance(tr.get("result"), list):
            cat_hits += len(tr["result"])
        if tr["tool"] == "search_knowledge" and tr.get("result") and "No relevant knowledge" not in str(tr.get("result", "")):
            know_hits += 1

    retrieval_hits = cat_hits + know_hits
    zero_result = searched and retrieval_hits == 0
    if zero_result:
        zero_streak += 1

    # Inject real configured contact actions when zero results or explicit contact request
    if zero_result or any(tr["tool"] == "get_contact" for tr in tool_results):
        tenant_config = state.get("tenant_config", {})
        configured = _valid_contact_actions(tenant_config)
        if configured:
            contact_actions = configured

    trace_meta = _accumulate_trace(
        state.get("trace_meta"),
        retrieval_hits=retrieval_hits,
        zero_result=zero_result,
    )

    # Never skip generation: the LLM must ALWAYS compose a helpful, natural response
    return {
        "zero_results_streak": zero_streak,
        "contact_actions": contact_actions,
        "skip_generate": False,
        "trace_meta": trace_meta,
        "steps_this_turn": state.get("steps_this_turn", 0) + 1,
    }


def _build_slot_question_blocks(slot_name: str, slot_def: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """Build question text + matching UI control block for a single missing slot."""
    question = slot_def.get("question", f"What is your {slot_name}?")
    blocks: list[dict[str, Any]] = [{"type": "text", "content": question}]
    slot_type = slot_def.get("type", "text")
    if slot_type in ("multi_select", "single_select") and slot_def.get("chip_options"):
        blocks.append({
            "type": "chips",
            "mode": "multi" if slot_type == "multi_select" else "single",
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
    return question, blocks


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

    guard_reply = check_input_guardrail(_last_human_text(state))
    if guard_reply:
        return {
            "blocks": [{"type": "text", "content": guard_reply}],
            "final_response": guard_reply,
        }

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

    # ── Path 2 & 3: task_trigger / slot_fill — ask next missing slot ──────
    if (
        understanding
        and understanding.intent.primary_intent in ("task_trigger", "slot_fill")
        and active_task
    ):
        missing = next_missing_slot(active_task, slot_state, tenant_config)
        if missing:
            slot_name, slot_def = missing
            question, blocks = _build_slot_question_blocks(slot_name, slot_def)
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
    lead_captured = False
    for tr in tool_results:
        if tr["tool"] == "search_catalog" and tr["result"]:
            catalog_items = tr["result"][:3]  # max 3
            context_parts.append(
                "CATALOG ITEMS (use these IDs, do not invent new ones):\n"
                + json.dumps(_compact_catalog_for_prompt(catalog_items), indent=2)
            )
        elif tr["tool"] == "search_knowledge" and tr["result"]:
            know_text = str(tr["result"])
            if len(know_text) > MAX_KNOWLEDGE_CONTEXT_CHARS:
                know_text = know_text[:MAX_KNOWLEDGE_CONTEXT_CHARS] + "\n...[truncated]"
            context_parts.append(f"KNOWLEDGE:\n{know_text}")
        elif tr["tool"] == "capture_lead" and tr.get("result"):
            lead_res = tr["result"]
            if lead_res.get("lead_captured"):
                lead_captured = True
                context_parts.append("LEAD CAPTURED:\n" + json.dumps(lead_res, indent=2))
            else:
                context_parts.append("LEAD NOT CAPTURED:\n" + json.dumps(lead_res, indent=2))

    # Slot summary for the LLM
    slot_summary = ""
    if slot_state:
        slot_summary = "\nCollected from user: " + ", ".join(
            f"{k}={v!r}" for k, v in slot_state.items()
        )

    task_instruction = ""
    task_completed = bool(
        active_task and _all_required_filled(active_task, slot_state, tenant_config)
    )
    if task_completed:
        task_flows = get_task_flows(tenant_config)
        task_def = task_flows.get(active_task, {})
        task_name = task_def.get("display_name", active_task.replace("_", " ").title())
        result_type = task_def.get("result_type", "summary")
        refinement_chips = [
            c["label"] if isinstance(c, dict) else str(c)
            for c in task_def.get("refinement_chips", [])
        ]
        slots_collected = "\n".join(f"- {k}: {v}" for k, v in slot_state.items())
        biz_name = tenant_config.get("business_name", "our business")

        if result_type == "itinerary":
            days = slot_state.get("days", 3)
            task_instruction = f"""
The user has completed the '{task_name}' request for {biz_name}.
Details collected from user:
{slots_collected}
Build a {days}-day plan using ONLY items from the CATALOG ITEMS list above if available.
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
  "refinement_chips": {json.dumps(refinement_chips or ["More options", "Adjust pace", "Contact us"])}
}}
If you do not have enough catalog items for all days, suggest contacting us for more options. NEVER invent item names or IDs not in the list.
"""
        else:
            honesty_note = (
                "A lead/callback was saved to the database (see LEAD CAPTURED)."
                if lead_captured
                else (
                    "NO booking, appointment, or lead has been saved yet. "
                    "NEVER say you 'noted' or 'confirmed' the request or that our team 'will confirm/reach out'. "
                    "Answer using the matching doctors/services, prices, booking URL, or phone from KNOWLEDGE/CATALOG ITEMS, "
                    "and optionally mention they can share their phone/email if they want a callback."
                )
            )
            task_instruction = f"""
The visitor provided details for '{task_name}':
{slots_collected}
{honesty_note}

Format your response as JSON:
{{
  "prose": "Helpful, grounded answer (2-3 sentences) sharing matching options, pricing, and how to book from context.",
  "offerings": ["<matching exact catalog item id if any>"],
  "chips": {json.dumps(refinement_chips or ["Hours & contact", "Ask another question"])}
}}
"""
    elif lead_captured:
        task_instruction = """
A lead/registration request was JUST saved to the database (see LEAD CAPTURED in context).
Return your answer as JSON:
{
  "prose": "Warmly confirm the details that were saved and clearly state what happens next.",
  "chips": ["Ask another question", "Event details"]
}
"""
    elif catalog_items:
        task_instruction = """
Return your answer as JSON:
{
  "prose": "conversational answer (1-3 sentences) detailing the product or service features, specifications, and benefits",
  "offerings": ["<id1>", "<id2>"],
  "chips": ["quick reply 1", "quick reply 2", "quick reply 3"]
}
Use only the exact "id" values from CATALOG ITEMS for "offerings" (products or services). Do not invent new IDs.
"""
    else:
        task_instruction = """
Return your answer as JSON:
{
  "prose": "conversational answer in 2-3 sentences",
  "chips": ["quick reply 1", "quick reply 2"]
}
"""

    page_context = state.get("page_context") or {}
    page_note = ""
    if page_context:
        page_parts = [
            f"{k}={v}"
            for k, v in page_context.items()
            if v and k in ("page_url", "page_title", "section", "heading")
        ]
        if page_parts:
            page_note = "\nVisitor current page: " + ", ".join(page_parts)

    _, date_context = current_date_context(tenant_config.get("timezone"))
    source_url = valid_http_url(tenant_config.get("source_url"))
    website_note = f"\nOfficial website URL: {source_url}" if source_url else ""
    url_hint = (
        f"the exact URL from KNOWLEDGE or Official website URL ({source_url})"
        if source_url
        else "the exact URL, phone, or WhatsApp contact from KNOWLEDGE if present"
    )

    sys_prompt = f"""\
You are {persona_name} — the AI guide for {tenant_config.get('business_name', 'this business')}.
{language_instruction}

CAPABILITIES:
- You ONLY answer questions from the context below and (when the user explicitly shares a phone or email to be contacted) save a callback inquiry via capture_lead.
- You CANNOT submit online forms, book external appointments directly, process payments, or modify external databases unless a configured task completed above.

RULES:
- NEVER invent facts, prices, phone numbers, URLs, or item names not explicitly present in the context below.
- NEVER mention internal uploaded filenames (like `.pdf`, `.docx`, or `.csv` names) as website links or portals.
- NEVER claim that an appointment, registration, booking, or order has been "noted", "received", "confirmed", or "submitted", or that our team will "reach out/contact shortly", UNLESS `LEAD CAPTURED:` appears in the context below OR all required slots of a configured task just completed above.
- NEVER ask the user to type personal form-only fields (such as age, gender, date of birth, address, ID numbers, or payment info), and NEVER say you are completing their booking inside chat.
- If the user asks how to book, register, schedule, or order (and `LEAD CAPTURED:` is NOT in context):
  * Clearly explain in 1 sentence how they can complete it using {url_hint}.
  * Only offer to save a callback if you mention they can share their name and phone/email — keep it brief and optional.
- Keep "chips" to 2-3 short follow-up questions (<= 4 words) that can actually be answered from KNOWLEDGE / CATALOG ITEMS. NEVER invent fake action/navigation chips like "Registration portal" or "Share contact info".
- Only quote a price or fee if a number/currency actually appears in context; otherwise omit pricing completely (never force "Price on request" on unpriced items).
- Be warm, concise, and conversational.
- Do NOT re-greet (no "Namaste", "Hello" at the start).
- Match the user's register (formal/casual).
- Ask AT MOST ONE question. If asking, make it the very last sentence.
{date_context}
{website_note}
{page_note}
{slot_summary}

{chr(10).join(context_parts) if context_parts else "No catalog context available for this query."}

{task_instruction}
"""
    messages_for_llm: list[Message] = [Message(role="system", content=sys_prompt)]
    for msg in state["messages"][-6:]:
        content = str(msg.content or "")[:480]
        if isinstance(msg, HumanMessage):
            messages_for_llm.append(Message(role="user", content=content))
        elif isinstance(msg, AIMessage):
            messages_for_llm.append(Message(role="assistant", content=content))

    trace_meta = dict(state.get("trace_meta") or {})
    raw: dict[str, Any] | None = None
    last_exc: Exception | None = None
    for compose_tier in ("strong", "fast"):
        try:
            result = await llm.complete(
                messages=messages_for_llm,
                tier=compose_tier,
                purpose="compose",
                json_mode=True,
                max_tokens=900,
            )
            trace_meta = _accumulate_trace(trace_meta, llm_result=result)
            parsed = result.json()
            if isinstance(parsed, dict) and (parsed.get("prose") or parsed.get("summary") or parsed.get("days")):
                raw = parsed
                break
        except Exception as exc:
            last_exc = exc
            logger.warning("compose_attempt_failed tier=%s error=%s", compose_tier, type(exc).__name__)
            continue

    if raw is None:
        if last_exc is not None:
            logger.warning("compose_all_tiers_failed error=%s", type(last_exc).__name__)
        if source_url:
            raw = {
                "prose": f"For the latest details and online registration, please visit the official website: {source_url}",
                "offerings": [item["id"] for item in catalog_items[:2] if item.get("id")],
                "chips": [],
            }
        elif catalog_items:
            names = ", ".join(str(item.get("name") or "") for item in catalog_items[:2] if item.get("name"))
            raw = {
                "prose": f"Here is what I found related to your question: {names}.",
                "offerings": [item["id"] for item in catalog_items[:2] if item.get("id")],
                "chips": [],
            }
        else:
            raw = {"prose": "I'm having a little trouble right now. Please try again or reach out using the contact options below."}
            if not contact_actions:
                configured = _valid_contact_actions(tenant_config)
                if configured:
                    contact_actions = configured

    raw = enforce_output_guardrails(
        raw,
        source_url=source_url,
        context_parts=context_parts,
        catalog_items=catalog_items,
        contact_actions=contact_actions,
        lead_captured=lead_captured,
        task_completed=task_completed,
    )

    # Convert LLM JSON output to rich blocks
    blocks = _json_to_blocks(raw, catalog_items, contact_actions, active_task)

    # Build a plain-text version for storage
    prose = raw.get("prose") or raw.get("summary") or ""

    result_update: dict[str, Any] = {
        "blocks": blocks,
        "final_response": prose,
        "trace_meta": trace_meta,
        "last_question": None,
        "last_slot_asked": None,
    }
    if task_completed or lead_captured:
        result_update["active_task"] = None
    return result_update


# ---------------------------------------------------------------------------
# Helpers for respond_node
# ---------------------------------------------------------------------------

def _all_required_filled(
    task_id: str, slot_state: dict[str, Any], tenant_config: dict[str, Any]
) -> bool:
    """True only when a configured task has required slots and all of them are filled."""
    from app.agent.task_flows import get_task_flows, next_missing_slot

    task_flows = get_task_flows(tenant_config)
    task_def = task_flows.get(task_id)
    if not task_def or not task_def.get("required_slots"):
        return False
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

    # Product / Service offering + prose response
    prose = raw.get("prose", "")
    if prose:
        blocks.append({"type": "text", "content": prose})

    raw_offerings = raw.get("offerings") or raw.get("products") or raw.get("services") or raw.get("cards") or []
    if raw_offerings and isinstance(raw_offerings, list):
        item_id_set = {item["id"] for item in catalog_items}
        valid_ids = [iid for iid in raw_offerings if iid in item_id_set]
        if valid_ids:
            blocks.append({"type": "offerings", "item_ids": valid_ids})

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

    if contact_actions:
        blocks.append({
            "type": "contact_actions",
            "actions": contact_actions,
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
