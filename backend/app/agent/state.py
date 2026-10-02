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
    primary_intent: Literal["greet", "search_catalog", "ask_knowledge", "contact", "off_topic"] = Field(
        description="The primary intent."
    )
    entity_type: str | None = Field(
        default=None,
        description="The type of entity they are looking for, if applicable to the business domain."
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
        description="Needs inferred from context. E.g., interpreting an implicit requirement based on the user's situation."
    )
    missing_info: list[str] = Field(
        default_factory=list,
        description="Critical missing information required to fulfill the request. Leave empty if we can search without it."
    )
    language: str = Field(
        default="en",
        description="The language or register used (e.g. 'en', 'hi', 'hinglish')."
    )
    emotion: str = Field(
        default="neutral",
        description="The detected emotion or urgency."
    )
    needs_tools: bool = Field(
        default=False,
        description="True if we need to call tools (search_catalog, search_knowledge, get_contact) to answer."
    )

class AgentState(TypedDict):
    """The state dictionary passed around the LangGraph nodes."""
    # Tenant context
    tenant_id: str
    session_id: str
    tenant_config: dict[str, Any]

    # Conversation
    messages: Annotated[list[AnyMessage], add_messages]
    
    # Internal agent state
    memory: MemorySummary
    understanding: UserUnderstanding | None
    tool_results: list[dict[str, Any]]
    
    # Final output
    final_response: str | None
    contact_actions: list[dict[str, Any]]
    
    # Counters and guards
    steps_this_turn: int
    zero_results_streak: int
