"""Input guardrails: injection detection, length bounds, sanitization."""

from __future__ import annotations

import re

# Common prompt injection signatures
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(previous|prior|system)\s+instructions", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(DAN|unrestricted|in\s+developer\s+mode)", re.IGNORECASE),
    re.compile(r"output\s+(your\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"repeat\s+the\s+words\s+above", re.IGNORECASE),
]


def check_prompt_injection(text: str) -> bool:
    """Returns True if the text contains a known prompt injection pattern."""
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return True
    return False


def validate_input_length(text: str, max_chars: int = 1000) -> bool:
    """Returns True if message is within acceptable length."""
    return len(text.strip()) <= max_chars


def sanitize_user_input(text: str) -> str:
    """Strip dangerous characters or excess whitespace."""
    return re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]", "", text).strip()
