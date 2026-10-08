"""Prompts vault and system instruction templates."""

from app.ai.prompts.system import (
    NO_CONTEXT_NOTE,
    OUTPUT_CONTRACT,
    build_system_prompt,
)
from app.ai.prompts.templates import (
    SYNTHESIZE_PROMPT_TEMPLATE,
    UNDERSTAND_PROMPT_TEMPLATE,
)

__all__ = [
    "NO_CONTEXT_NOTE",
    "OUTPUT_CONTRACT",
    "build_system_prompt",
    "UNDERSTAND_PROMPT_TEMPLATE",
    "SYNTHESIZE_PROMPT_TEMPLATE",
]
