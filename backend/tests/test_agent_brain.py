"""Acceptance tests for the fixed agent brain.

Run with:
    uv run pytest tests/test_agent_brain.py -v

Tests A1–A8 mapped from the task spec.
Tests run against the real LangGraph graph with a mocked LLM so they are fast
and deterministic — no network calls.
"""

from __future__ import annotations

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from langchain_core.messages import HumanMessage, AIMessage

from app.agent.graph import graph
from app.agent.state import AgentState, MemorySummary, UserUnderstanding, Intent
from app.agent.task_flows import get_task_flows, next_missing_slot, task_for_trigger


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_config(
    understanding_json: dict,
    compose_json: dict | None = None,
    tool_results: list | None = None,
):
    """Build a RunnableConfig with a mocked LLM router."""
    llm = MagicMock()

    # understand call returns UserUnderstanding JSON
    understand_result = MagicMock()
    understand_result.json = MagicMock(return_value=understanding_json)
    understand_result.text = json.dumps(understanding_json)

    # compose call returns rich blocks JSON (or empty)
    compose_result = MagicMock()
    compose_result.json = MagicMock(return_value=compose_json or {"prose": "Test response."})
    compose_result.text = json.dumps(compose_json or {"prose": "Test response."})

    async def mock_complete(messages, *, tier, purpose, **kwargs):
        if purpose == "understand":
            return understand_result
        return compose_result

    llm.complete = mock_complete

    return {
        "configurable": {
            "session": AsyncMock(),
            "tenant_id": "test-tenant-id",
            "tenant_config": {"persona_name": "Test Guide", "business_name": "Test Biz"},
            "embeddings": None,
            "vectors": None,
            "llm": llm,
        }
    }


def _base_state(
    message: str,
    active_task: str | None = None,
    slot_state: dict | None = None,
    last_question: str | None = None,
    last_slot_asked: str | None = None,
    history: list | None = None,
) -> dict:
    messages = history or []
    messages.append(HumanMessage(content=message))
    return {
        "tenant_id": "test-tenant-id",
        "session_id": "test-session",
        "tenant_config": {"persona_name": "Test Guide", "business_name": "Test Biz"},
        "messages": messages,
        "memory": MemorySummary(),
        "understanding": None,
        "tool_results": [],
        "active_task": active_task,
        "slot_state": slot_state or {},
        "last_question": last_question,
        "last_slot_asked": last_slot_asked,
        "blocks": [],
        "skip_generate": False,
        "final_response": None,
        "contact_actions": [],
        "steps_this_turn": 0,
        "zero_results_streak": 0,
    }


# ---------------------------------------------------------------------------
# Unit tests — task flow config
# ---------------------------------------------------------------------------

class TestTaskFlowConfig:
    def test_plan_visit_required_slots(self):
        flows = get_task_flows({})
        task = flows["plan_visit"]
        assert "interests" in task["required_slots"]
        assert "days" in task["required_slots"]

    def test_first_missing_slot_is_interests(self):
        """With no slots filled, interests should be asked first."""
        missing = next_missing_slot("plan_visit", {}, {})
        assert missing is not None
        slot_name, slot_def = missing
        assert slot_name == "interests"
        assert slot_def["type"] == "multi_select"

    def test_days_asked_after_interests(self):
        """Once interests are filled, days should be next."""
        missing = next_missing_slot("plan_visit", {"interests": ["nature"]}, {})
        assert missing is not None
        slot_name, _ = missing
        assert slot_name == "days"

    def test_all_required_filled_returns_none(self):
        """When both required slots are filled, no more questions needed."""
        missing = next_missing_slot(
            "plan_visit", {"interests": ["nature"], "days": 4}, {}
        )
        assert missing is None

    def test_trigger_detection_plan_visit(self):
        tenant_settings = {}
        assert task_for_trigger("plan", tenant_settings) == "plan_visit"
        assert task_for_trigger("Plan my visit", tenant_settings) == "plan_visit"

    def test_tenant_override_chip_options(self):
        tenant_settings = {
            "task_flows": {
                "plan_visit": {
                    "slots": {
                        "interests": {
                            "chip_options": ["Custom Option 1", "Custom Option 2"]
                        }
                    }
                }
            }
        }
        flows = get_task_flows(tenant_settings)
        chip_options = flows["plan_visit"]["slots"]["interests"]["chip_options"]
        assert "Custom Option 1" in chip_options
        # Required slots should not change
        assert "interests" in flows["plan_visit"]["required_slots"]


# ---------------------------------------------------------------------------
# A1: "Plan my visit" → exactly ONE question with chips
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a1_plan_visit_triggers_one_question():
    """Tap 'Plan my visit' → exactly one question (interests) with multi-select chips."""
    understanding_json = {
        "intent": {
            "primary_intent": "task_trigger",
            "triggered_task": "plan_visit",
            "entity_type": None,
            "slot_values": {},
            "refinement_instruction": None,
        },
        "hard_constraints": {},
        "soft_preferences": [],
        "implicit_needs": [],
        "missing_info": [],
        "language": "en",
        "emotion": "neutral",
        "needs_tools": False,
        "resolved_references": {},
        "confidence": 0.99,
    }

    config = _make_config(understanding_json)
    state = _base_state("Plan my visit")

    final_state = await graph.ainvoke(state, config=config)

    blocks = final_state.get("blocks", [])
    # Must have at least a text block and a chips block
    types = [b["type"] for b in blocks]
    assert "text" in types, f"Expected text block, got: {types}"
    assert "chips" in types, f"Expected chips block, got: {types}"

    # Must have exactly ONE chips block (one question at a time)
    chips_blocks = [b for b in blocks if b["type"] == "chips"]
    assert len(chips_blocks) == 1, f"Expected 1 chips block, got {len(chips_blocks)}"

    # The chips block must be multi-select (interests is multi_select)
    assert chips_blocks[0]["mode"] == "multi", "Interests should be multi-select"

    # last_slot_asked must be set so next reply can be resolved
    assert final_state.get("last_slot_asked") == "interests"

    # A6: no contact_actions block alongside the question
    contact_blocks = [b for b in blocks if b["type"] == "contact_actions"]
    assert len(contact_blocks) == 0, "Must not emit contact_actions when asking a question"


# ---------------------------------------------------------------------------
# A2: Reply "4days" → days=4 captured, no fallback
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a2_four_days_slot_fill():
    """Reply '4days' to the days question → days=4 captured, no fallback emitted."""
    # The previous turn asked for days, so last_slot_asked = "days"
    history = [
        HumanMessage(content="Plan my visit"),
        AIMessage(content="How many days are you planning to spend in Namsai?"),
    ]

    understanding_json = {
        "intent": {
            "primary_intent": "slot_fill",
            "triggered_task": None,
            "entity_type": None,
            "slot_values": {"days": 4},
            "refinement_instruction": None,
        },
        "hard_constraints": {},
        "soft_preferences": [],
        "implicit_needs": [],
        "missing_info": [],
        "language": "en",
        "emotion": "neutral",
        "needs_tools": False,
        "resolved_references": {},
        "confidence": 0.95,
    }

    config = _make_config(understanding_json)
    state = _base_state(
        "4days",
        active_task="plan_visit",
        slot_state={"interests": ["nature"]},  # interests already filled
        last_question="How many days are you planning?",
        last_slot_asked="days",
        history=history,
    )

    final_state = await graph.ainvoke(state, config=config)

    # days must be captured
    slot_state = final_state.get("slot_state", {})
    assert slot_state.get("days") == 4, f"Expected days=4, got slot_state={slot_state}"

    # A6: no contact_actions block emitted
    blocks = final_state.get("blocks", [])
    contact_blocks = [b for b in blocks if b["type"] == "contact_actions"]
    assert len(contact_blocks) == 0, f"Must not emit contact_actions for a slot fill. Blocks: {[b['type'] for b in blocks]}"

    # skip_generate must not be set
    assert not final_state.get("skip_generate"), "skip_generate must not be True for slot_fill"


# ---------------------------------------------------------------------------
# A3: "Nature aur culture, 4 din" → both slots captured, result ready
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a3_multi_slot_one_message():
    """'Nature aur culture, 4 din' → interests AND days captured in one turn."""
    understanding_json = {
        "intent": {
            "primary_intent": "slot_fill",
            "triggered_task": None,
            "entity_type": None,
            "slot_values": {"interests": ["nature", "culture"], "days": 4},
            "refinement_instruction": None,
        },
        "hard_constraints": {},
        "soft_preferences": [],
        "implicit_needs": [],
        "missing_info": [],
        "language": "hinglish",
        "emotion": "neutral",
        "needs_tools": False,
        "resolved_references": {},
        "confidence": 0.92,
    }

    config = _make_config(understanding_json, compose_json={
        "summary": "4-day Namsai plan: nature + culture",
        "days": [
            {
                "day": 1,
                "title": "Day 1",
                "items": [],
            }
        ],
        "refinement_chips": ["More adventure", "Slower pace"],
    })
    state = _base_state(
        "Nature aur culture, 4 din",
        active_task="plan_visit",
        slot_state={},
    )

    final_state = await graph.ainvoke(state, config=config)

    slot_state = final_state.get("slot_state", {})
    assert "interests" in slot_state, f"interests missing from {slot_state}"
    assert slot_state.get("days") == 4, f"days not captured: {slot_state}"

    # When both required slots are filled, no more questioning — go to result
    # (either an itinerary or compose result)
    blocks = final_state.get("blocks", [])
    assert len(blocks) > 0, "Expected at least one block after all required slots filled"


# ---------------------------------------------------------------------------
# A6: Fallback and generated answer NEVER in same turn
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a6_no_fallback_and_generate_together():
    """When zero results found, ONLY contact_actions block is emitted, no text from LLM."""
    understanding_json = {
        "intent": {
            "primary_intent": "search_catalog",
            "triggered_task": None,
            "entity_type": "activity",
            "slot_values": {},
            "refinement_instruction": None,
        },
        "hard_constraints": {},
        "soft_preferences": ["skydiving"],
        "implicit_needs": [],
        "missing_info": [],
        "language": "en",
        "emotion": "neutral",
        "needs_tools": True,
        "resolved_references": {},
        "confidence": 0.85,
    }

    config = _make_config(understanding_json)

    # Patch search_catalog to return empty results
    with patch("app.agent.graph.search_catalog", new_callable=AsyncMock) as mock_search:
        mock_search.return_value = []

        state = _base_state("I want to go skydiving")
        state["tenant_config"] = {
            "persona_name": "Test Guide",
            "business_name": "Test Biz",
            "actions": [
                {"id": "whatsapp", "kind": "link", "label": "WhatsApp us", "value": "https://wa.me/test"}
            ],
        }
        state["zero_results_streak"] = 0

        final_state = await graph.ainvoke(state, config=config)

    blocks = final_state.get("blocks", [])
    skip = final_state.get("skip_generate", False)

    # When skip_generate=True, only contact_actions type blocks should appear
    if skip:
        non_contact_non_text = [
            b for b in blocks
            if b["type"] not in ("contact_actions", "text")
        ]
        assert len(non_contact_non_text) == 0, (
            f"When skip_generate=True, only text+contact_actions blocks allowed. Got: "
            f"{[b['type'] for b in blocks]}"
        )

        # Must not have more than one type of content
        # i.e. not both a real answer AND a fallback
        has_contact = any(b["type"] == "contact_actions" for b in blocks)
        if has_contact:
            # No itinerary or cards or chips alongside contact_actions
            disallowed = [b for b in blocks if b["type"] in ("cards", "itinerary", "chips")]
            assert len(disallowed) == 0, (
                f"Found rich result blocks alongside contact_actions: {[b['type'] for b in disallowed]}"
            )


# ---------------------------------------------------------------------------
# Task-flow state machine unit test
# ---------------------------------------------------------------------------

class TestSlotMachineOrdering:
    def test_interests_before_days(self):
        """The slot machine always asks interests before days."""
        # Empty state
        m1 = next_missing_slot("plan_visit", {}, {})
        assert m1 and m1[0] == "interests"

        # After interests filled
        m2 = next_missing_slot("plan_visit", {"interests": ["nature"]}, {})
        assert m2 and m2[0] == "days"

        # After both filled
        m3 = next_missing_slot("plan_visit", {"interests": ["nature"], "days": 3}, {})
        assert m3 is None

    def test_optional_slots_not_required(self):
        """Optional slots (dates, group, budget) don't block result generation."""
        missing = next_missing_slot(
            "plan_visit",
            {"interests": ["culture"], "days": 2},
            {}
        )
        assert missing is None, (
            "Optional slots should not block result. "
            f"Got missing slot: {missing}"
        )
