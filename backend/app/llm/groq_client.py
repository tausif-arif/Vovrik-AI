"""Groq client. The development provider and the one that must not become production.

Two Groq constraints shape this code, and both are documented rather than worked
around silently:

1. No streaming with structured outputs. So `json_mode` and `stream` are mutually
   exclusive at the router, not here: asking for both is a programming error and is
   rejected loudly.
2. OpenAI-compatible wire format. That is why this is a plain httpx client instead
   of an SDK: it is a POST to one endpoint, and a dependency would buy nothing.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Sequence
from typing import Any

import httpx

from app.llm.base import (
    LLMBadRequest,
    LLMChunk,
    LLMResult,
    LLMUnavailable,
    LLMUsage,
    Message,
    Purpose,
    Tier,
    Timer,
    ToolSpec,
)

ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"


class GroqClient:
    provider = "groq"

    def __init__(
        self,
        api_key: str,
        *,
        timeout_seconds: int = 30,
        max_retries: int = 2,
        temperature: float = 0.2,
    ) -> None:
        if not api_key:
            raise LLMBadRequest("groq api key is not configured")
        self._client = httpx.AsyncClient(
            base_url="https://api.groq.com/openai/v1",
            timeout=httpx.Timeout(timeout_seconds, connect=10.0),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )
        self._temperature = temperature
        self._max_retries = max_retries

    # -- non-streaming ------------------------------------------------------

    async def complete(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        tier: Tier,
        purpose: Purpose,
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
        tools: Sequence[ToolSpec] | None = None,
    ) -> LLMResult:
        if tools and json_mode:
            # Groq rejects the combination outright. Failing here, with a clear
            # message, beats a 400 from the provider on every single call.
            raise LLMBadRequest("groq cannot combine tool calling with json_mode")

        payload = _payload(messages, model, self._temperature, temperature, max_tokens)
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.parameters,
                    },
                }
                for tool in tools
            ]
            # Groq requires the model to be told when to use tools; without this it
            # often answers in prose and never calls anything.
            payload["tool_choice"] = "auto"

        body, latency_ms = await self._post(payload)
        choice = (body.get("choices") or [{}])[0]
        message = choice.get("message") or {}

        return LLMResult(
            text=message.get("content") or "",
            usage=_usage(body.get("usage") or {}),
            model=body.get("model") or model,
            provider=self.provider,
            latency_ms=latency_ms,
            finish_reason=choice.get("finish_reason"),
            tool_calls=[_tool_call(call) for call in message.get("tool_calls") or []],
        )

    # -- streaming ---------------------------------------------------------

    async def stream(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        tier: Tier,
        purpose: Purpose,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[LLMChunk]:
        payload = _payload(messages, model, self._temperature, temperature, max_tokens)
        payload["stream"] = True

        try:
            async with self._client.stream("POST", "/chat/completions", json=payload) as response:
                if response.status_code >= 400:
                    detail = (await response.aread()).decode("utf-8", "replace")[:500]
                    raise _classify(response.status_code, detail)

                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    chunk = line[5:].strip()
                    if not chunk or chunk == "[DONE]":
                        continue
                    try:
                        event = json.loads(chunk)
                    except json.JSONDecodeError:
                        # A partial SSE frame. Skipping is right: the alternative is
                        # failing a conversation over one malformed line.
                        continue
                    for choice in event.get("choices") or []:
                        delta = (choice.get("delta") or {}).get("content") or ""
                        finish = choice.get("finish_reason")
                        if delta or finish:
                            yield LLMChunk(
                                delta=delta,
                                model=event.get("model") or model,
                                provider=self.provider,
                                finish_reason=finish,
                            )
        except httpx.TimeoutException as exc:
            raise LLMUnavailable(f"groq timed out: {type(exc).__name__}") from exc
        except httpx.HTTPError as exc:
            raise LLMUnavailable(f"groq transport error: {type(exc).__name__}") from exc

    async def aclose(self) -> None:
        await self._client.aclose()

    # -- transport ---------------------------------------------------------

    async def _post(self, payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
        """POST with retries on the failures worth retrying.

        Returns the body and the latency of the attempt that succeeded, not the sum
        across attempts: a latency report should show what a user waited for, and
        the failed attempts are visible separately in the retry count.
        """
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            timer = Timer()
            try:
                response = await self._client.post("/chat/completions", json=payload)
            except httpx.TimeoutException as exc:
                last_error = LLMUnavailable("groq request timed out")
                if attempt < self._max_retries:
                    continue
                raise last_error from exc
            except httpx.HTTPError as exc:
                raise LLMUnavailable(f"groq transport error: {type(exc).__name__}") from exc

            if response.status_code < 400:
                return response.json(), timer.elapsed_ms

            detail = response.text[:500]
            if response.status_code in (429, 500, 502, 503, 529) and attempt < self._max_retries:
                # Rate limited or the provider is briefly unhealthy. Both are worth
                # another attempt; a 400 is not, so it is raised immediately.
                last_error = _classify(response.status_code, detail)
                continue
            raise _classify(response.status_code, detail)

        raise last_error or LLMUnavailable("groq request failed")


def _payload(
    messages: Sequence[Message],
    model: str,
    default_temperature: float,
    temperature: float | None,
    max_tokens: int | None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": m.role, "content": m.content} for m in messages
        ],
        "temperature": default_temperature if temperature is None else temperature,
    }
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    return payload


def _usage(raw: dict[str, Any]) -> LLMUsage:
    details = raw.get("prompt_tokens_details") or {}
    return LLMUsage(
        input_tokens=int(raw.get("prompt_tokens") or 0),
        output_tokens=int(raw.get("completion_tokens") or 0),
        # Groq reports discounted prompt tokens separately when a hit lands.
        cached_tokens=int(details.get("cached_tokens") or 0),
    )


def _tool_call(call: dict[str, Any]) -> dict[str, Any]:
    function = call.get("function") or {}
    raw_arguments = function.get("arguments") or "{}"
    try:
        arguments = json.loads(raw_arguments)
    except json.JSONDecodeError:
        arguments = {"_raw": raw_arguments}
    return {
        "id": call.get("id"),
        "name": function.get("name"),
        "arguments": arguments,
    }


def _classify(status_code: int, detail: str) -> Exception:
    """Turn a provider status code into the right exception.

    The split matters: `LLMBadRequest` is a 400 to our caller, `LLMUnavailable` is
    what triggers the fallback path and the contact-action response.
    """
    if status_code in (400, 401, 403, 404, 422):
        return LLMBadRequest(f"groq rejected the request ({status_code}): {detail}")
    if status_code == 429:
        return LLMUnavailable(f"groq rate limited: {detail}")
    if status_code >= 500:
        return LLMUnavailable(f"groq unavailable ({status_code}): {detail}")
    return LLMUnavailable(f"groq failed ({status_code}): {detail}")
