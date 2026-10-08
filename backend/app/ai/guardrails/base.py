"""Base interfaces and protocols for AI guardrails."""

from __future__ import annotations

from typing import Protocol, Any
from dataclasses import dataclass


@dataclass(frozen=True)
class GuardrailResult:
    """Result of a guardrail evaluation."""
    is_safe: bool
    reason: str | None = None
    sanitized_output: str | None = None
    metadata: dict[str, Any] | None = None


class BaseInputGuard(Protocol):
    """Protocol for pre-generation input guardrails."""
    def validate(self, prompt: str) -> GuardrailResult:
        ...


class BaseOutputGuard(Protocol):
    """Protocol for post-generation output guardrails."""
    def validate(self, response: str, context: list[str]) -> GuardrailResult:
        ...
