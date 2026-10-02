import json
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, START, END

from app.agent.state import AgentState, UserUnderstanding, MemorySummary, Intent
from app.agent.tools import (
    search_catalog, 
    get_item, 
    search_knowledge, 
    get_contact, 
    check_availability
)
from app.llm.router import LLMRouter

# --- Nodes ---

async def understand_node(state: AgentState, config: RunnableConfig) -> dict:
    """Uses a fast model to parse the user's intent and extract constraints."""
    llm: LLMRouter = config["configurable"]["llm"]
    
    tenant_config = state.get("tenant_config", {})
    business_name = tenant_config.get("business_name", "our business")
    
    schema_json = json.dumps(UserUnderstanding.model_json_schema(), indent=2)
    system_prompt = f"""You are the understanding module of an AI assistant for {business_name}.
Extract the user's intent, constraints, and implicit needs from their latest message.
Return a JSON object matching the following JSON schema:

{schema_json}

Ensure the output is strictly valid JSON.
"""
    from app.llm.base import Message
    
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    
    # Convert Langchain messages to our internal Message format
    internal_messages = []
    for msg in messages:
        role = "system" if isinstance(msg, SystemMessage) else "user" if isinstance(msg, HumanMessage) else "assistant"
        internal_messages.append(Message(role=role, content=msg.content))
        
    try:
        result = await llm.complete(
            messages=internal_messages,
            tier="fast",
            purpose="understand",
            json_mode=True
        )
        data = json.loads(result.text)
        response = UserUnderstanding.model_validate(data)
    except Exception as e:
        # Fallback understanding if parsing fails or LLM rejects
        response = UserUnderstanding(
            intent=Intent(primary_intent="off_topic", entity_type=None),
            needs_tools=False
        )
    
    # Ensure memory is updated with slots
    memory = state.get("memory", MemorySummary())
    if response:
        for k, v in response.hard_constraints.items():
            memory.extracted_slots[k] = v
            
    return {
        "understanding": response,
        "memory": memory,
        "steps_this_turn": state.get("steps_this_turn", 0) + 1
    }

async def retrieve_node(state: AgentState, config: RunnableConfig) -> dict:
    """Executes necessary tools based on the understanding."""
    understanding = state.get("understanding")
    if not understanding or not understanding.needs_tools or not understanding.intent:
        return {"tool_results": []}
        
    # Manual routing for Slice 1 to ensure reliability without relying on LLM tool calling quirks
    results = []
    intent = understanding.intent.primary_intent
    
    if intent == "search_catalog":
        res = await search_catalog(
            entity_type=understanding.intent.entity_type,
            filters=understanding.hard_constraints,
            semantic_query=" ".join(understanding.soft_preferences + understanding.implicit_needs),
            config=config
        )
        results.append({"tool": "search_catalog", "result": res})
        
    elif intent == "ask_knowledge":
        # Just use the last user message
        last_msg = next((m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None)
        query = last_msg.content if last_msg else ""
        res = await search_knowledge(query, config)
        results.append({"tool": "search_knowledge", "result": res})
        
    elif intent == "contact":
        res = await get_contact(None, config)
        results.append({"tool": "get_contact", "result": res})
        
    return {
        "tool_results": state.get("tool_results", []) + results,
        "steps_this_turn": state.get("steps_this_turn", 0) + 1
    }

async def evaluate_node(state: AgentState, config: RunnableConfig) -> dict:
    """Evaluates if the retrieval was successful. If not, can trigger fallback or refinement."""
    # For Slice 1, if we searched catalog and got 0 results, we could relax constraints.
    # We will just increment zero_results_streak to influence the respond node.
    tool_results = state.get("tool_results", [])
    zero_streak = state.get("zero_results_streak", 0)
    contact_actions = state.get("contact_actions", [])
    
    for tr in tool_results:
        if tr["tool"] == "search_catalog" and not tr["result"]:
            zero_streak += 1
        if tr["tool"] == "search_knowledge" and "No relevant knowledge" in tr["result"]:
            zero_streak += 1
            
    # Auto-inject contact actions if we hit a wall or if user explicitly asked to contact
    if zero_streak > 0 or any(tr["tool"] == "get_contact" for tr in tool_results):
        tenant_config = state.get("tenant_config", {})
        contact_actions = tenant_config.get("contact_actions", tenant_config.get("actions", []))
        if not contact_actions:
            contact_actions = [
                {"id": "whatsapp", "kind": "whatsapp", "label": "Chat on WhatsApp", "value": "+919876543210"},
                {"id": "phone", "kind": "phone", "label": "Call Us", "value": "+919876543210"}
            ]
            
    return {
        "zero_results_streak": zero_streak,
        "contact_actions": contact_actions,
        "steps_this_turn": state.get("steps_this_turn", 0) + 1
    }

async def respond_node(state: AgentState, config: RunnableConfig) -> dict:
    """Uses a strong model to compose the final response to the user."""
    llm: LLMRouter = config["configurable"]["llm"]
    tenant_config = state.get("tenant_config", {})
    understanding = state.get("understanding")
    
    sys_msg = f"""You are an AI Guide for {tenant_config.get('persona_name', 'our business')}.
{tenant_config.get('greeting', '')}

RULES:
- Be warm and concise.
- If nothing matches, be honest and helpful.
- If you don't know a price, say 'Price on request'.
- Ask at most ONE question.
- Do not repeat yourself.
- Match the user's language (e.g. Hinglish).
- NEVER invent facts. Use only the provided context.
"""
    
    context_msg = "Context from database:\n"
    for tr in state.get("tool_results", []):
        context_msg += f"- {tr['tool']}:\n{json.dumps(tr['result'], indent=2)}\n\n"
        
    if state.get("zero_results_streak", 0) > 0:
        context_msg += "\nNOTE: We found NO results for their exact constraints. Offer an honest alternative or a contact option."
        
    messages = [
        SystemMessage(content=sys_msg),
        SystemMessage(content=context_msg),
    ] + state["messages"]
    
    # We don't actually generate here if we're streaming out to the user in widget_turn.py!
    # Wait, in widget_turn.py, it says "StreamingResponse(_stream_turn(...))"
    # LangGraph CAN stream tokens, but it's easier to just let LangGraph do the thought process
    # and then return the final messages to be streamed.
    
    # For Slice 1, we will just return the assembled messages so `widget_turn.py` can stream them.
    # Actually, we should probably generate the response here so we have a fully functional graph.
    # If we generate here, we can't easily yield tokens back to the FastAPI response unless we use LangGraph's streaming.
    # We'll just build the prompt messages in the graph and return them.
    # Let's add a "respond_messages" to state, and the router can stream it.
    
    pass

# --- Edges ---
def should_retrieve(state: AgentState) -> Literal["retrieve", "respond"]:
    und = state.get("understanding")
    if und and und.needs_tools:
        return "retrieve"
    return "respond"

# --- Graph ---
workflow = StateGraph(AgentState)

workflow.add_node("understand", understand_node)
workflow.add_node("retrieve", retrieve_node)
workflow.add_node("evaluate", evaluate_node)
workflow.add_node("respond", respond_node) # Might just be a prompt builder

workflow.add_edge(START, "understand")
workflow.add_conditional_edges("understand", should_retrieve)
workflow.add_edge("retrieve", "evaluate")
workflow.add_edge("evaluate", "respond")
workflow.add_edge("respond", END)

graph = workflow.compile()
