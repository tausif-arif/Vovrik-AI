"""OpenAI client. The likely production provider.

Same OpenAI-compatible shape as groq, so the request builder is shared rather than
duplicated. What differs is worth naming: OpenAI supports streaming, tool calling
and strict JSON together, so this client does not carry groq's mutual-exclusion
check, and it prices from `usage` rather than needing a per-model override.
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

BASE_URL = "https://api.openai.com/v1"


class OpenAIClient:
    provider = "openai"

    def __init__(
        self,
        api_key: str,
        *,
        timeout_seconds: int = 30,
        max_retries: int = 2,
        temperature: float = 0.2,
    ) -> None:
        if not api_key:
            raise LLMBadRequest("openai api key is not configured")
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            timeout=httpx.Timeout(timeout_seconds, connect=10.0),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )
        self._temperature = temperature
        self._max_retries = max_retries

    def complete(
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
        payload = self._payload(messages, model, temperature, max_tokens)
        if json_mode:
            # `json_object` rather than `json_schema`: schema mode needs the model to
            # support it, and this is the portable subset across the three providers.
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
            payload["tool_choice"] = "auto"

        body, latency_ms = self._post(payload)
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
        payload = self._payload(messages, model, temperature, max_tokens)
        payload["stream"] = True
        payload["stream_options"] = {"include_usage": True}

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
            raise LLMUnavailable(f"openai timed out: {type(exc).__name__}") from exc
        except httpx.HTTPError as exc:
            raise LLMUnavailable(f"openai transport error: {type(exc).__name__}") from exc

    async def aclose(self) -> None:
        await self._client.aclose()

    def _payload(
        self,
        messages: Sequence[Message],
        model: str,
        temperature: float | None,
        max_tokens: int | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": self._temperature if temperature is None else temperature,
        }
        if max_tokens is not None:
            # `max_tokens` is deprecated in favour of `max_completion_tokens` on
            # reasoning models, but the deprecated field is the one every current
            # model accepts, so this stays until a model forces the change.
            payload["max_tokens"] = max_tokens
        return payload

    def _post(self, payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            timer = Timer()
            try:
                response = self._client.post("/chat/completions", json=payload)
            except httpx.TimeoutException as exc:
                last_error = LLMUnavailable("openai request timed out")
                if attempt < self._max_retries:
                    continue
                raise last_error from exc
            except httpx.HTTPError as exc:
                raise LLMUnavailable(f"openai transport error: {type(exc).__name__}") from exc

            if response.status_code < 400:
                return response.json(), timer.elapsed_ms

            detail = response.text[:500]
            retryable = (408, 429, 500, 502, 503, 504)
            if response.status_code in retryable and attempt < self._max_retries:
                last_error = _classify(response.status_code, detail)
                continue
            raise _classify(response.status_code, detail)

        raise last_error or LLMUnavailable("openai request failed")


def _usage(raw: dict[str, Any]) -> LLMUsage:
    details = raw.get("prompt_tokens_details") or {}
    return LLMUsage(
        input_tokens=int(raw.get("prompt_tokens") or 0),
        output_tokens=int(raw.get("completion_tokens") or 0),
        cached_tokens=int(details.get("cached_tokens") or 0),
    )


def _tool_call(call: dict[str, Any]) -> dict[str, Any]:
    function = call.get("function") or {}
    raw_arguments = function.get("arguments") or "{}"
    try:
        arguments = json.loads(raw_arguments)
    except json.JSONDecodeError:
        arguments = {"_raw": raw_arguments}
    return {"id": call.get("id"), "name": function.get("name"), "arguments": arguments}


def _classify(status_code: int, detail: str) -> Exception:
    if status_code in (400, 401, 403, 404, 422):
        return LLMBadRequest(f"openai rejected the request ({status_code}): {detail}")
    if status_code == 429:
        return LLMUnavailable(f"openai rate limited: {detail}")
    if status_code >= 500:
        return LLMUnavailable(f"openai unavailable ({status_code}): {detail}")
    return LLMUnavailable(f"openai failed ({status_code}): {detail}")
