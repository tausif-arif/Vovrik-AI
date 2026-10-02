"""The agent's internal contracts (app.md L44-46, L102(g)).

These are the shapes that make the agent a state machine rather than a prompt with hopes
attached. The model is only ever allowed to *choose* things — an intent, a filter, an
item id. Every fact it returns is validated here, and every id it names is hydrated from
the database by the server. That is what enforces principle 1 (app.md L16): the model
cannot invent a price or a phone number because it has nowhere to put one.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# A filter value is a scalar or a small list. Deliberately narrow: a filter that could
# hold a nested object is a place for a model to hide a fabricated answer.
FilterValue = str | int | float | bool | list[str] | list[int] | list[float]

Intent = Literal[
    "search",
    "availability",
    "price",
    "details",
    "book",
    "enquire",
    "contact",
    "hours",
    "policy",
    "greeting",
    "thanks",
    "goodbye",
    "complaint",
    "out_of_scope",
    "unclear",
]


class HardConstraints(BaseModel):
    """Things the result must satisfy, or there is no result.

    Distinct from soft preferences because the whole point of relaxing is that these stay
    fixed. If a hard constraint could be dropped along with the soft ones, "relax until
    something matched" would quietly break the promise the agent made.
    """

    model_config = ConfigDict(extra="forbid")

    entity_type: str | None = Field(
        default=None,
        description="Catalogue entity the user is asking about, based on the tenant's domain.",
    )
    location: str | None = None
    budget_max: float | None = Field(
        default=None, description="Maximum the user will pay, in the tenant's currency."
    )
    budget_min: float | None = None
    dates_from: str | None = Field(default=None, description="ISO date, inclusive.")
    dates_to: str | None = Field(default=None, description="ISO date, inclusive.")
    party_size: int | None = Field(default=None, ge=1, le=500)
    tags: list[str] = Field(
        default_factory=list,
        description="Tags that must ALL be present, e.g. riverside, veg_only.",
    )

    @field_validator("dates_from", "dates_to")
    @classmethod
    def _iso_date(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            from datetime import date

            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"'{value}' is not an ISO date (YYYY-MM-DD)") from exc
        return value

    @model_validator(mode="after")
    def _ordered(self) -> HardConstraints:
        if (
            self.budget_min is not None
            and self.budget_max is not None
            and self.budget_min > self.budget_max
        ):
            raise ValueError("budget_min cannot be greater than budget_max")
        if (
            self.dates_from is not None
            and self.dates_to is not None
            and self.dates_from > self.dates_to
        ):
            raise ValueError("dates_from cannot be after dates_to")
        return self


class SoftPreferences(BaseModel):
    """Nice-to-haves, relaxed in a defined order when results are weak."""

    model_config = ConfigDict(extra="forbid")

    tags: list[str] = Field(default_factory=list)
    vibe: str | None = Field(default=None, description="e.g. quiet, family, romantic.")
    language: str | None = Field(default=None, description="Reply language.")
    notes: list[str] = Field(default_factory=list)


class MissingInfo(BaseModel):
    """One gap that would materially change the results."""

    model_config = ConfigDict(extra="forbid")

    field: str = Field(description="What is unknown, e.g. party_size, dates_from.")
    reason: str = Field(description="Why the answer would differ without it.")
    # One question per turn (app.md L49). Enforced here so a model that emits three
    # cannot reach the widget as three stacked questions.
    question: str = Field(max_length=200)


class TurnUnderstanding(BaseModel):
    """The structured output of the understand step (app.md L46)."""

    model_config = ConfigDict(extra="forbid")

    intents: list[Intent] = Field(
        min_length=1,
        max_length=3,
        description="Ordered by confidence. The first drives tool selection.",
    )
    hard: HardConstraints = Field(default_factory=HardConstraints)
    soft: SoftPreferences = Field(default_factory=SoftPreferences)
    implicit_needs: list[str] = Field(
        default_factory=list,
        description="Unstated requirements inferred from context, e.g. 'travelling with "
        "parents' implies senior_friendly, easy access, quiet.",
    )
    resolved_references: dict[str, str] = Field(
        default_factory=dict,
        description="Resolved from conversation memory, e.g. {'the second one': item id}.",
    )
    missing: list[MissingInfo] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification: MissingInfo | None = None
    urgency: Literal["none", "normal", "high", "emergency"] = "none"
    emotion: Literal["neutral", "happy", "confused", "frustrated", "upset"] = "neutral"
    language: str = Field(default="en", description="Reply language, e.g. en, hi, hinglish.")
    # Named `tone_register`, not `register`: `register` shadows a BaseModel method,
    # which is both a warning and a trap for anyone refactoring later.
    tone_register: Literal["casual", "polite", "formal"] = "polite"
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    is_small_talk: bool = False

    @field_validator("missing")
    @classmethod
    def _one_question(cls, value: list[MissingInfo]) -> list[MissingInfo]:
        # Truncated rather than rejected. A model returning three gaps is still right
        # about the ones it listed; refusing the whole understanding over that would
        # throw away good signal to enforce a rule the graph also enforces.
        return value[:1]

    @model_validator(mode="after")
    def _clarification_consistent(self) -> TurnUnderstanding:
        if self.needs_clarification and self.clarification is None:
            # Never ask without saying what to ask: the widget renders
            # `clarification.question`, and an absent one renders an empty bubble.
            first = self.missing[0] if self.missing else None
            self.clarification = first or MissingInfo(
                field="unknown",
                reason="the request is ambiguous",
                question="Could you tell me a bit more about what you need?",
            )
        if not self.needs_clarification:
            self.clarification = None
        return self


class ToolCallRecord(BaseModel):
    """One tool invocation, recorded on the trace (app.md L20, L61)."""

    model_config = ConfigDict(extra="forbid")

    tool: str = Field(max_length=64)
    arguments: dict[str, object] = Field(default_factory=dict)
    step: int = Field(default=1, ge=1)
    ok: bool = True
    result_count: int = 0
    result_ids: list[str] = Field(default_factory=list)
    error_code: str | None = None
    latency_ms: int = 0


class CatalogItem(BaseModel):
    """A hydrated catalogue item, returned to the model as data.

    `id` is a real row id from `catalog_item`, never something the model composed. This is
    the record the server hands the widget to render as a card.
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    entity_type: str
    name: str
    headline: str | None = None
    description: str | None = None
    attributes: dict[str, object] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    price_min: float | None = None
    price_max: float | None = None
    currency: str | None = None
    price_state: str = "unknown"
    availability_state: str = "unknown"
    contact: dict[str, object] = Field(default_factory=dict)
    location: dict[str, object] = Field(default_factory=dict)
    media: list[dict[str, object]] = Field(default_factory=list)
    score: float = 0.0
    matched_by: str = Field(
        default="", description="Which filter or search term produced this hit."
    )
    # Set when the agent dropped a constraint to include this result, so the reply can
    # say why ("1.5 km further, but pure veg on request") instead of pretending it was a
    # clean match (app.md L50).
    trade_off: str | None = None


class ItemSummary(BaseModel):
    """What the model is shown mid-graph: ids and names only.

    Prices and contact details are intentionally absent. The model picks what to talk
    about from this, then the server hydrates the full record for the response. That split
    is what makes "the LLM returns item IDs; the server hydrates details" real rather
    than aspirational (app.md L16).
    """

    model_config = ConfigDict(extra="forbid")

    items: list[Annotated[CatalogItem, "full record"]] = Field(default_factory=list)


class AgentState(BaseModel):
    """The LangGraph state (app.md L44)."""

    model_config = ConfigDict(extra="forbid")

    tenant_id: str
    conversation_id: str | None = None
    session_id: str
    user_message: str
    history: list[dict[str, str]] = Field(default_factory=list)
    memory_summary: str | None = None

    understanding: TurnUnderstanding | None = None
    plan: list[ToolCallRecord] = Field(default_factory=list)
    results: list[CatalogItem] = Field(default_factory=list)
    knowledge: list[str] = Field(default_factory=list)
    step_count: int = 0
    relaxed: list[str] = Field(
        default_factory=list, description="Constraints already dropped, in order."
    )
    # Which relaxation step we are on, so the order is applied once and in sequence
    # rather than repeatedly and all at once.
    relaxation_step: int = 0

    answer: str | None = None
    contact_actions: list[dict[str, str]] = Field(default_factory=list)
    offer_handoff: bool = False
    failure: str | None = None
    provider: str | None = None
    model: str | None = None
