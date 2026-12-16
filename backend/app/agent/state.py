"""LangGraph state for one agent turn.

Additions over the original:
  - ``active_task``    – task_id being executed (e.g. "plan_visit"), or None
  - ``slot_state``     – accumulated slot values across turns (persists in session)
  - ``last_question``  – the exact question text the agent asked in the previous turn
                         (used to resolve short answers like "4days", "yes", "cheaper")
  - ``last_slot_asked``– which slot name was asked last (resolves ambiguous answers)
  - ``blocks``         – rich response blocks produced by respond_node
  - ``skip_generate``  – set by evaluate_node; prevents compose LLM from running
                         when a fallback was already emitted in this turn

All original fields are preserved unchanged.
"""

import uuid
from typing import Annotated, Any, Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

class MemorySummary(BaseModel):
    """The rolling summary and extracted slots over the session."""
    summary: str = Field(
        default="",
        description="A running summary of the conversation so far."
    )
    extracted_slots: dict[str, Any] = Field(
        default_factory=dict,
        description="Slots extracted like 'dates', 'group_size', 'budget', 'preferences'."
    )

class Intent(BaseModel):
    """An intent extracted from the user's message."""
    primary_intent: Literal[
        "greet",
        "search_catalog",
        "ask_knowledge",
        "contact",
        "capture_lead",    # user provided contact info (phone/email) to register/enquire/book
        "off_topic",
        "slot_fill",       # short answer that fills a slot asked in the previous turn
        "task_trigger",    # user tapped a chip / typed a task name
        "refine",          # "more adventure", "cheaper", "the second one"
    ] = Field(description="The primary intent.")
    entity_type: str | None = Field(
        default=None,
        description="The type of entity they are looking for, if applicable to the business domain."
    )
    search_query: str | None = Field(
        default=None,
        description=(
            "Clean, typo-corrected, context-resolved search query for knowledge/catalog retrieval "
            "(e.g. 'i want refgistrtion' after discussing Marathon -> 'Golden Pagoda Marathon 2027 registration fees link')."
        ),
    )
    # Resolved slot values extracted from this message.
    # E.g. "4days" → {"days": 4}, "nature aur culture" → {"interests": ["nature", "culture"]}
    slot_values: dict[str, Any] = Field(
        default_factory=dict,
        description="Slot name → value pairs extracted from the user's message."
    )
    # For refinement intents: how should the existing result change?
    refinement_instruction: str | None = Field(
        default=None,
        description="Plain-English instruction for how to refine the previous result."
    )
    # task_id being triggered (only for task_trigger intent)
    triggered_task: str | None = Field(
        default=None,
        description="Which task was triggered (e.g. 'plan_visit')."
    )

class UserUnderstanding(BaseModel):
    """Structured understanding of the user's message."""
    intent: Intent
    hard_constraints: dict[str, Any] = Field(
        default_factory=dict,
        description="Non-negotiable constraints, e.g. dates, specific location."
    )
    soft_preferences: list[str] = Field(
        default_factory=list,
        description="Nice-to-have preferences that the user mentioned but are not strict requirements."
    )
    implicit_needs: list[str] = Field(
        default_factory=list,
        description=(
            "Needs inferred from context. E.g., 'with my parents' implies "
            "senior_friendly, easy access, quiet."
        )
    )
    missing_info: list[str] = Field(
        default_factory=list,
        description=(
            "AT MOST ONE item: the single most important missing piece of information. "
            "Leave empty if we can search or answer without it."
        ),
        max_length=1,
    )
    language: str = Field(
        default="en",
        description="The language or register used (e.g. 'en', 'hi', 'hinglish'). Reply in the same."
    )
    emotion: str = Field(
        default="neutral",
        description="The detected emotion or urgency."
    )
    needs_tools: bool = Field(
        default=False,
        description=(
            "True if we need to call tools (search_catalog, search_knowledge, get_contact) "
            "to answer. False for slot_fill, greet, off_topic, task_trigger intents."
        )
    )
    # Resolved references from conversation context
    # e.g. "the second one" → item id from previous results
    resolved_references: dict[str, str] = Field(
        default_factory=dict,
        description="Resolved from conversation memory, e.g. {'the second one': item_id}."
    )
    confidence: float = Field(
        default=0.8,
        ge=0.0,
        le=1.0,
        description="How confident the model is in this understanding."
    )


class AgentState(TypedDict):
    """The state dictionary passed around the LangGraph nodes.

    Fields added vs original:
      active_task, slot_state, last_question, last_slot_asked, blocks, skip_generate
    """
    # Tenant context
    tenant_id: str
    session_id: str
    conversation_id: str | None
    tenant_config: dict[str, Any]
    page_context: dict[str, Any] | None

    # Conversation
    messages: Annotated[list[AnyMessage], add_messages]

    # Internal agent state
    memory: MemorySummary
    understanding: UserUnderstanding | None
    tool_results: list[dict[str, Any]]

    # ── NEW: task-flow state ────────────────────────────────────────────
    # Which task is in progress, e.g. "plan_visit". None means free chat.
    active_task: str | None
    # Accumulated slot values for the active task.
    # Persists across turns inside a session.
    slot_state: dict[str, Any]
    # The exact question text the agent asked in the previous assistant turn.
    # Used to resolve short user answers ("4days" → days slot).
    last_question: str | None
    # Which slot was being asked in the previous turn.
    last_slot_asked: str | None
    # Rich response blocks produced by respond_node.
    blocks: list[dict[str, Any]]
    # When True, the stream generator must NOT call the compose LLM.
    # Set by evaluate_node when a zero-result fallback is emitted.
    skip_generate: bool
    # ───────────────────────────────────────────────────────────────────

    # Final output
    final_response: str | None
    contact_actions: list[dict[str, Any]]

    # Telemetry & observability
    trace_meta: dict[str, Any]

    # Counters and guards
    steps_this_turn: int
    zero_results_streak: int
