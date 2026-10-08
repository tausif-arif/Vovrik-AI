"""Compiled LangGraph conversational workflow."""

from __future__ import annotations

from langgraph.graph import StateGraph, START, END
from app.ai.graph.state import AgentState
from app.ai.graph.nodes import (
    understand_node,
    retrieve_node,
    evaluate_node,
    respond_node,
    should_retrieve,
)
from app.agent.graph import graph, workflow


def build_agent_graph() -> StateGraph:
    """Build and assemble the conversational state machine graph."""
    wf = StateGraph(AgentState)
    wf.add_node("understand", understand_node)
    wf.add_node("retrieve", retrieve_node)
    wf.add_node("evaluate", evaluate_node)
    wf.add_node("respond", respond_node)

    wf.add_edge(START, "understand")
    wf.add_conditional_edges("understand", should_retrieve)
    wf.add_edge("retrieve", "evaluate")
    wf.add_edge("evaluate", "respond")
    wf.add_edge("respond", END)
    return wf


__all__ = ["graph", "workflow", "build_agent_graph"]
