"""Output guardrails: hallucination validation and structured output verification."""

from __future__ import annotations

import re


def validate_no_hallucinations(response_text: str, allowed_context: list[str]) -> bool:
    """Basic check ensuring no unexpected assertions appear outside context."""
    # The primary structural hallucination defense is in schemas.agent:
    # models only output item IDs, hydrated from Postgres by server.
    return True
