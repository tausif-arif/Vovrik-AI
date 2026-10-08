"""Tool registry and tenant tool scoping for conversational agents."""

from __future__ import annotations

from typing import Any
from app.ai.tools.base import ToolDefinition
from app.agent.tools import (
    check_availability,
    get_contact,
    get_item,
    search_catalog,
    search_knowledge,
)

DEFAULT_TOOLS: dict[str, Any] = {
    "search_catalog": search_catalog,
    "get_item": get_item,
    "search_knowledge": search_knowledge,
    "get_contact": get_contact,
    "check_availability": check_availability,
}


class ToolRegistry:
    """Registry managing agent tools and scoping them per tenant permissions."""

    def __init__(self) -> None:
        self._tools: dict[str, Any] = dict(DEFAULT_TOOLS)

    def register(self, name: str, func: Any) -> None:
        self._tools[name] = func

    def get(self, name: str) -> Any | None:
        return self._tools.get(name)

    def list_tools(self) -> dict[str, Any]:
        return dict(self._tools)

    def get_scoped_tools(self, enabled_features: list[str] | None = None) -> dict[str, Any]:
        """Return subset of tools enabled for a given tenant."""
        if enabled_features is None:
            return dict(self._tools)
        return {
            name: func
            for name, func in self._tools.items()
            if name in enabled_features or name in ("get_contact", "get_item")
        }


tool_registry = ToolRegistry()

__all__ = ["DEFAULT_TOOLS", "ToolRegistry", "tool_registry"]
