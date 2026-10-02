"""The LLM interface every provider implements, plus the parts that are the same
for all of them.

Only one interface here, and one reason for it: the provider genuinely changes
(groq in development, a paid provider in production) and nothing else does. Usage
accounting, JSON extraction and error classification are shared because every
provider needs them and getting them slightly different per provider is how cost
reporting drifts.

Messages are a small local type rather than a provider SDK type, so the agent
never imports a vendor package and swapping providers cannot ripple into business
logic.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Literal, Protocol

Role = Literal["system", "user", "assistant", "tool"]
Tier = Literal["fast", "strong"]
Purpose = Literal["understand", "compose", "summarize", "judge", "map", "embed", "rerank"]


@dataclass(frozen=True)
class Message:
    role: Role
    content: str
    name: str | None = None


@dataclass(frozen=True)
class ToolSpec:
    """A tool offered to the model.

    Kept deliberately minimal. On groq, tool calling and strict JSON are mutually
    exclusive, so which of those a call uses is decided by the router and the
    caller, not guessed at here.
    """

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class LLMUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True)
class LLMResult:
    text: str
    usage: LLMUsage
    model: str
    provider: str
    latency_ms: int
    finish_reason: str | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    # Set when the router had to leave the configured provider.
    fallback_used: bool = False

    def json(self) -> Any:
        """Parse the response as JSON, tolerating a fenced block.

        Models wrap JSON in ```json fences often enough that treating that as a
        failure would mean retries, and retries cost money and latency. Stripping
        the fence is cheaper than being strict.
        """
        return extract_json(self.text)


@dataclass(frozen=True)
class LLMChunk:
    """One streamed fragment. `delta` is empty on the final chunk."""

    delta: str
    model: str
    provider: str
    finish_reason: str | None = None


class LLMUnavailable(Exception):
    """The provider could not be used.

    Split out from generic errors because the gateway turns this one into the
    contact-action fallback path, while a bad request stays a 400. Conflating them
    would mean either failing a user's conversation over a provider blip or
    hiding a real bug behind a cheerful fallback.
    """


class LLMBadRequest(Exception):
    """The request itself is wrong. Retrying will not help."""


# ---------------------------------------------------------------------------
# pricing
# ---------------------------------------------------------------------------

# USD per million tokens, keyed by (provider, model). Deliberately a literal table
# rather than a settings value: prices change on the provider's schedule, not ours,
# and a cost report that silently uses last quarter's numbers is worse than none.
#
# An unknown model costs 0. That is intentional and it is also the reason
# `priced_models_are_configured` exists: cost per tenant is only meaningful while
# the models in use are actually in here.
PRICES: dict[tuple[str, str], tuple[float, float]] = {
    ("groq", "openai/gpt-oss-20b"): (0.10, 0.50),
    ("groq", "openai/gpt-oss-120b"): (0.15, 0.75),
    ("openai", "gpt-4o-mini"): (0.15, 0.60),
    ("openai", "gpt-4o"): (2.50, 10.00),
    ("gemini", "gemini-2.0-flash"): (0.10, 0.40),
    ("gemini", "gemini-2.0-flash-lite"): (0.075, 0.30),
}


def cost_usd(provider: str, model: str, usage: LLMUsage) -> Decimal:
    """Cost of one call, rounded to the column's precision."""
    rates = PRICES.get((provider, model))
    if rates is None:
        return Decimal("0")
    input_rate, output_rate = rates
    cost = (
        Decimal(usage.input_tokens - usage.cached_tokens) * Decimal(str(input_rate))
        + Decimal(usage.cached_tokens) * Decimal(str(input_rate)) / 2
        + Decimal(usage.output_tokens) * Decimal(str(output_rate))
    ) / Decimal(1_000_000)
    return cost.quantize(Decimal("0.000001"))


def priced_models_are_configured(provider: str, models: Sequence[str]) -> bool:
    """Whether every model in use has a known price."""
    return all((provider, model) in PRICES for model in models)


# ---------------------------------------------------------------------------
# JSON extraction
# ---------------------------------------------------------------------------

_FENCE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.IGNORECASE)


def extract_json(text: str) -> Any:
    """Parse JSON from a model response, or raise ValueError.

    Tries the whole string, then a fenced block, then the outermost `{...}` or
    `[...]`. The last step is what saves a response that has a sentence of
    preamble in front of the payload.
    """
    candidates = [text, _FENCE.sub("", text).strip()]
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        end = text.rfind(closer)
        if start != -1 and end > start:
            candidates.append(text[start : end + 1])

    for candidate in candidates:
        if not candidate:
            continue
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    raise ValueError("model response did not contain valid JSON")


# ---------------------------------------------------------------------------
# the interface
# ---------------------------------------------------------------------------


class LLMClient(Protocol):
    """What the agent needs from a provider.

    `complete` is non-streaming and returns everything; `stream` yields fragments
    and is only usable when the caller does not need strict JSON.
    """

    provider: str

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
    ) -> LLMResult: ...

    def stream(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        tier: Tier,
        purpose: Purpose,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[LLMChunk]: ...

    async def aclose(self) -> None: ...


def new_request_id() -> str:
    return str(uuid.uuid4())


class Timer:
    """Monotonic stopwatch for latency, which is what a report should show.

    `time.monotonic` rather than a wall clock: an NTP step during a call would
    otherwise produce a negative latency in the usage table.
    """

    def __init__(self) -> None:
        self._start = time.monotonic()

    @property
    def elapsed_ms(self) -> int:
        return int((time.monotonic() - self._start) * 1000)
