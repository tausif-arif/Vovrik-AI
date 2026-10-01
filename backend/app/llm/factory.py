"""Factory for building clients and the router from configuration.

This is the only place that reads secrets. The rest of the codebase never instantiates
a provider directly; it asks the router to make a call. That avoids scattering
`api_key` lookups and makes it impossible to call the wrong provider by accident.
"""

from app.config import Settings
from app.llm.base import LLMBadRequest, LLMClient
from app.llm.gemini_client import GeminiClient
from app.llm.groq_client import GroqClient
from app.llm.openai_client import OpenAIClient
from app.llm.router import CircuitBreakers, LLMRouter


def create_llm_client(settings: Settings, provider: str | None = None) -> LLMClient:
    """Create a single provider client."""
    provider_name = (provider or settings.llm_provider).lower()
    if provider_name == "groq":
        if not settings.groq_api_key:
            raise LLMBadRequest("groq_api_key not configured")
        return GroqClient(
            settings.groq_api_key,
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
            temperature=settings.llm_temperature,
        )
    if provider_name == "openai":
        if not settings.openai_api_key:
            raise LLMBadRequest("openai_api_key not configured")
        return OpenAIClient(
            settings.openai_api_key,
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
            temperature=settings.llm_temperature,
        )
    if provider_name == "gemini":
        if not settings.google_api_key:
            raise LLMBadRequest("google_api_key not configured")
        return GeminiClient(
            settings.google_api_key,
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
            temperature=settings.llm_temperature,
        )
    raise LLMBadRequest(f"unknown llm provider: {provider_name}")


def create_llm_router(settings: Settings) -> LLMRouter:
    """Create a router with primary and optional fallback.

    The fallback exists to keep the chat widget functional when the primary provider
    has an outage. It is only built if both the fallback provider is named and its
    key exists. If the key is missing, we still create the primary and no fallback:
    logging would be inappropriate in this module, and the caller can decide whether
    to disable the conversation path.
    """
    primary = create_llm_client(settings, settings.llm_provider)
    fallback_client: LLMClient | None = None
    if settings.llm_fallback_provider:
        try:
            fallback_client = create_llm_client(settings, settings.llm_fallback_provider)
        except LLMBadRequest:
            fallback_client = None
    return LLMRouter(
        primary=primary,
        fallback=fallback_client,
        settings=settings,
        breakers=CircuitBreakers(),
    )
