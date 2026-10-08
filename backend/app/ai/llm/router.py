"""LLM router with fallback mechanisms and circuit breaking."""

from __future__ import annotations

from app.llm.router import CircuitBreakers, CircuitState, LLMRouter

CircuitBreaker = CircuitBreakers  # Alias for convenience

__all__ = ["CircuitBreaker", "CircuitBreakers", "CircuitState", "LLMRouter"]
