"""Gemini client.

The odd one out: a different wire format and a different safety-settings shape.
Two differences are load-bearing rather than cosmetic.

1. `system_instruction` is a separate field, not a message with role `system`.
   Putting the system prompt in the messages array works and is quietly worse:
   it consumes the turn budget and can be reordered by the model.
2. Gemini has its own safety filter, which can block or soften a legitimate travel
   or medical answer on its own. `safety_settings` below relaxes only the categories
   that cause false refusals for this product's content (a hospital name, a
   procedure) and leaves harassment and hate-speech blocking alone. Turning all of
   them off to "fix" a refusal would be the wrong trade for a medical tenant.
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

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

# BLOCK_NONE is what we want for these two and only these two. A catalogue of
# hospitals or a description of a procedure trips the filters that were designed
# for generated content, not for retrieved reference data.
SAFETY_SETTINGS = [
    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
]


class GeminiClient:
    provider = "gemini"

    def __init__(
        self,
        api_key: str,
        *,
        timeout_seconds: int = 30,
        max_retries: int = 2,
        temperature: float = 0.2,
    ) -> None:
        if not api_key:
            raise LLMBadRequest("google api key is not configured")
        self._api_key = api_key
        self._client = httpx.AsyncClient(
            base_url=BASE_URL,
            timeout=httpx.Timeout(timeout_seconds, connect=10.0),
            headers={"Content-Type": "application/json"},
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
        system_prompt, turns = _split_system(messages)
        payload = self._payload(turns, system_prompt, temperature, max_tokens)

        generation_config = payload["generationConfig"]
        if json_mode:
            generation_config["responseMimeType"] = "application/json"
        if tools:
            payload["tools"] = [
                {
                    "functionDeclarations": [
                        {
                            "name": tool.name,
                            "description": tool.description,
                            "parameters": _strip_schema(tool.parameters),
                        }
                        for tool in tools
                    ]
                }
            ]

        body, latency_ms = self._post(model, payload)
        candidates = body.get("candidates") or [{}]
        candidate = candidates[0]
        parts = (candidate.get("content") or {}).get("parts") or []

        text = "".join(part.get("text") or "" for part in parts)
        tool_calls = [
            _tool_call(part["functionCall"])
            for part in parts
            if isinstance(part.get("functionCall"), dict)
        ]

        return LLMResult(
            text=text,
            usage=_usage(body.get("usageMetadata") or {}),
            model=body.get("modelVersion") or model,
            provider=self.provider,
            latency_ms=latency_ms,
            finish_reason=candidate.get("finishReason"),
            tool_calls=tool_calls,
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
        system_prompt, turns = _split_system(messages)
        payload = self._payload(turns, system_prompt, temperature, max_tokens)

        url = f"{model}:streamGenerateContent?alt=sse&key={self._api_key}"
        try:
            async with self._client.stream("POST", url, json=payload) as response:
                if response.status_code >= 400:
                    detail = (await response.aread()).decode("utf-8", "replace")[:500]
                    raise _classify(response.status_code, detail)

                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    chunk = line[5:].strip()
                    if not chunk:
                        continue
                    try:
                        event = json.loads(chunk)
                    except json.JSONDecodeError:
                        continue
                    for candidate in event.get("candidates") or []:
                        parts = (candidate.get("content") or {}).get("parts") or []
                        delta = "".join(part.get("text") or "" for part in parts)
                        finish = candidate.get("finishReason")
                        if delta or finish:
                            yield LLMChunk(
                                delta=delta,
                                model=event.get("modelVersion") or model,
                                provider=self.provider,
                                finish_reason=finish,
                            )
        except httpx.TimeoutException as exc:
            raise LLMUnavailable(f"gemini timed out: {type(exc).__name__}") from exc
        except httpx.HTTPError as exc:
            raise LLMUnavailable(f"gemini transport error: {type(exc).__name__}") from exc

    async def aclose(self) -> None:
        await self._client.aclose()

    def _payload(
        self,
        turns: list[dict[str, Any]],
        system_prompt: str | None,
        temperature: float | None,
        max_tokens: int | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "contents": turns,
            "generationConfig": {
                "temperature": self._temperature if temperature is None else temperature,
            },
            "safetySettings": SAFETY_SETTINGS,
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        if max_tokens is not None:
            payload["generationConfig"]["maxOutputTokens"] = max_tokens
        return payload

    def _post(self, model: str, payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
        url = f"{model}:generateContent?key={self._api_key}"
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            timer = Timer()
            try:
                response = self._client.post(url, json=payload)
            except httpx.TimeoutException as exc:
                last_error = LLMUnavailable("gemini request timed out")
                if attempt < self._max_retries:
                    continue
                raise last_error from exc
            except httpx.HTTPError as exc:
                raise LLMUnavailable(f"gemini transport error: {type(exc).__name__}") from exc

            if response.status_code < 400:
                return response.json(), timer.elapsed_ms

            detail = response.text[:500]
            if response.status_code in (429, 500, 502, 503, 504) and attempt < self._max_retries:
                last_error = _classify(response.status_code, detail)
                continue
            raise _classify(response.status_code, detail)

        raise last_error or LLMUnavailable("gemini request failed")


def _split_system(messages: Sequence[Message]) -> tuple[str | None, list[dict[str, Any]]]:
    """Pull the system prompt out and map roles to Gemini's two accepted values."""
    system_parts: list[str] = []
    turns: list[dict[str, Any]] = []
    for message in messages:
        if message.role == "system":
            system_parts.append(message.content)
        elif message.role in ("user", "assistant"):
            # Gemini names these `user` and `model`. `tool` has no equivalent and is
            # not supported by this client; the router rejects it rather than
            # silently dropping a tool result.
            turns.append(
                {
                    "role": "user" if message.role == "user" else "model",
                    "parts": [{"text": message.content}],
                }
            )
        elif message.role == "tool":
            raise LLMBadRequest("gemini client does not accept tool messages")
    system_prompt = "\n\n".join(system_parts) if system_parts else None
    return system_prompt, turns


def _strip_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Gemini rejects JSON Schema keywords it does not implement.

    `$schema`, `additionalProperties` and `$defs` are the usual offenders. Rather
    than hand-maintaining a second schema dialect, drop the ones that carry no
    validation meaning and leave the rest alone.
    """
    unsupported = {"$schema", "additionalProperties", "$defs", "definitions"}

    def clean(node: Any) -> Any:
        if isinstance(node, dict):
            return {
                key: clean(value)
                for key, value in node.items()
                if key not in unsupported
            }
        if isinstance(node, list):
            return [clean(item) for item in node]
        return node

    return clean(schema)


def _usage(raw: dict[str, Any]) -> LLMUsage:
    return LLMUsage(
        input_tokens=int(raw.get("promptTokenCount") or 0),
        output_tokens=int(raw.get("candidatesTokenCount") or 0),
        cached_tokens=int(raw.get("cachedContentTokenCount") or 0),
    )


def _tool_call(function_call: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": function_call.get("name"),
        "name": function_call.get("name"),
        "arguments": function_call.get("args") or {},
    }


def _classify(status_code: int, detail: str) -> Exception:
    if status_code in (400, 401, 403, 404, 422):
        return LLMBadRequest(f"gemini rejected the request ({status_code}): {detail}")
    if status_code == 429:
        return LLMUnavailable(f"gemini rate limited: {detail}")
    if status_code >= 500:
        return LLMUnavailable(f"gemini unavailable ({status_code}): {detail}")
    return LLMUnavailable(f"gemini failed ({status_code}): {detail}")
