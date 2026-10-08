"""Base tool definitions and protocols for the AI agent."""

from __future__ import annotations

from typing import Any, Callable, Coroutine
from dataclasses import dataclass
from langchain_core.runnables.config import RunnableConfig

ToolFunc = Callable[..., Coroutine[Any, Any, Any]]


@dataclass(frozen=True)
class ToolDefinition:
    """Metadata and execution pointer for an AI agent tool."""
    name: str
    description: str
    func: ToolFunc
    parameters_schema: dict[str, Any] | None = None
