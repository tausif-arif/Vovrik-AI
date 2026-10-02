"""Failover router and circuit breaker.

The problem this solves: a turn makes several LLM calls, and each one is a network
call to somebody else's computer. If that provider is rate limiting or down, a
visitor gets a broken chat widget. The widget has a contract for this: it renders
contact actions. So the router's job is to fail over fast enough that the fallback
still looks like the product working.

Two mechanisms, doing different jobs:

- **Failover**: the configured provider failed, try the fallback provider once.
- **Circuit breaker**: stop trying a provider that is consistently failing, for a
  cooling-off period. Without this, every request during an outage pays the full
  timeout before failing over, and the widget's users all stare at a spinner. With
  it, the second request during an outage goes straight to the fallback.

The breaker is per-process and in-memory. That is the right scope for now: it
protects one instance from hammering a dead provider, which is the actual problem.
Distributing breaker state across instances would need shared storage and buys
little until there are enough instances for the coordination to matter.

Half-open is the state people get wrong. After the cooldown, one request is let
through to test the water. If it succeeds the provider is healthy again; if it
fails the cooldown restarts. Letting all requests through at once is how a provider
still recovering gets knocked over again.
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import dataclass, field
from enum import Enum

from app.config import Settings
from app.llm.base import (
    LLMBadRequest,
    LLMChunk,
    LLMClient,
    LLMResult,
    LLMUnavailable,
    Message,
    Purpose,
    Tier,
    ToolSpec,
    cost_usd,
)

# A provider has to be this unreliable, this many times, before we stop trying it.
# Two is deliberately low: one transient 500 during a deploy should not open the
# breaker, and three slow failures means the user is already waiting too long.
FAILURE_THRESHOLD = 3
COOLDOWN_SECONDS = 30.0
# A provider that has been failing for longer than this is not coming back inside a
# request's lifetime, so the breaker stays open rather than letting traffic through.
MAX_OPEN_SECONDS = 300.0


class CircuitState(Enum):
    CLOSED = "closed"      # healthy, traffic flows
    OPEN = "open"          # failing, traffic goes to the fallback
    HALF_OPEN = "half_open"  # cooldown elapsed, one probe allowed


@dataclass
class _Breaker:
    """Failure accounting for a single provider."""

    failures: int = 0
    opened_at: float | None = None
    probing: bool = False

    def state(self, now: float) -> CircuitState:
        if self.opened_at is None:
            return CircuitState.CLOSED
        elapsed = now - self.opened_at
        if elapsed >= MAX_OPEN_SECONDS:
            return CircuitState.OPEN
        if elapsed >= COOLDOWN_SECONDS:
            return CircuitState.HALF_OPEN
        return CircuitState.OPEN

    def allows_request(self, now: float) -> bool:
        current = self.state(now)
        if current is CircuitState.CLOSED:
            return True
        if current is CircuitState.HALF_OPEN:
            # Exactly one probe. The flag is what makes this a half-open breaker
            # rather than a full reopen at every cooldown boundary.
            if self.probing:
                return False
            self.probing = True
            return True
        return False

    def record_success(self) -> None:
        self.failures = 0
        self.opened_at = None
        self.probing = False

    def record_failure(self, now: float) -> None:
        self.failures += 1
        self.probing = False
        if self.failures >= FAILURE_THRESHOLD:
            self.opened_at = now


@dataclass
class CircuitBreakers:
    """Breakers keyed by provider name."""

    breakers: dict[str, _Breaker] = field(default_factory=dict)
    now: Callable[[], float] = time.monotonic

    def allows(self, provider: str) -> bool:
        return self._for(provider).allows_request(self.now())

    def success(self, provider: str) -> None:
        self._for(provider).record_success()

    def failure(self, provider: str) -> None:
        self._for(provider).record_failure(self.now())

    def state(self, provider: str) -> CircuitState:
        return self._for(provider).state(self.now())

    def _for(self, provider: str) -> _Breaker:
        return self.breakers.setdefault(provider, _Breaker())


class LLMRouter:
    """Picks a provider per call, and records what it cost.

    Tier decides the model, not the provider: `fast` is the cheap model for
    understanding, `strong` is the expensive one for composing. Keeping the
    provider decision separate from the model decision is what makes the two
    independent, which is the point of having tiers at all.
    """

    def __init__(
        self,
        primary: LLMClient,
        settings: Settings,
        fallback: LLMClient | None = None,
        breakers: CircuitBreakers | None = None,
    ) -> None:
        self.primary = primary
        self.fallback = fallback
        self.settings = settings
        self.breakers = breakers or CircuitBreakers()

    def model_for(self, tier: Tier) -> str:
        if tier == "fast":
            return self.settings.llm_fast_model
        strong = self.settings.llm_strong_model
        if self.fallback is not None and self.settings.llm_fallback_model:
            # The fallback has its own model only when it was configured with one;
            # otherwise the strong model is reused, which is right for a second
            # provider that happens to host the same model.
            return self.settings.llm_fallback_model
        return strong

    def _candidates(self, tier: Tier) -> list[tuple[LLMClient, str, bool]]:
        """Providers to try, in order, with the model each should use for this tier.

        The tier is threaded through rather than hardcoded to `strong`. Hardcoding it
        meant every understanding call — the cheapest, most frequent call in the system,
        and the one the fast model exists for — actually ran on the expensive model.
        """
        plan: list[tuple[LLMClient, str, bool]] = []
        if self.breakers.allows(self.primary.provider):
            plan.append((self.primary, self._model_for(tier, None), False))
        if self.fallback is not None and self.breakers.allows(self.fallback.provider):
            plan.append((self.fallback, self._model_for(tier, True), True))
        return plan

    def _model_for(self, tier: Tier, is_fallback: bool | None) -> str:
        """The model for a tier, on the primary provider or the fallback.

        `is_fallback` is `None` for the primary. The fallback has its own model only when
        one was configured for it; otherwise the same tier's primary model name is reused,
        which is correct for a second provider that happens to host the same model.
        """
        if not is_fallback:
            return self.model_for(tier)
        return self.settings.llm_fallback_model or self.model_for(tier)

    async def complete(
        self,
        messages: Sequence[Message],
        *,
        tier: Tier,
        purpose: Purpose,
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
        tools: Sequence[ToolSpec] | None = None,
        on_result: Callable[[LLMResult], None] | None = None,
    ) -> LLMResult:
        """Run one call, failing over once before giving up.

        A bad request is never retried on another provider: the same request would
        be rejected the same way, and a 400 is the caller's bug, not the provider's
        outage.
        """
        plan = self._candidates(tier)
        if not plan:
            raise LLMUnavailable(
                "every configured llm provider is unavailable right now"
            )

        last_error: Exception | None = None
        for client, model, used_fallback in plan:
            try:
                result = await client.complete(
                    messages,
                    model=model,
                    tier=tier,
                    purpose=purpose,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                    tools=tools,
                )
            except LLMBadRequest:
                raise
            except LLMUnavailable as exc:
                self.breakers.failure(client.provider)
                last_error = exc
                continue

            self.breakers.success(client.provider)
            if used_fallback:
                result = _mark_fallback(result)
            if on_result is not None:
                on_result(result)
            return result

        raise LLMUnavailable(
            f"all llm providers failed; last error: {last_error}"
        ) from last_error

    async def stream(
        self,
        messages: Sequence[Message],
        *,
        tier: Tier,
        purpose: Purpose,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[LLMChunk]:
        """Stream one turn.

        No failover mid-stream: a partially delivered answer cannot be un-sent, and
        the client already has text on screen. If the primary fails before any chunk
        is produced, falling over is still safe, so that case is handled and anything
        after the first chunk is not.
        """
        plan = self._candidates(tier)
        if not plan:
            raise LLMUnavailable("every configured llm provider is unavailable right now")

        started = False
        last_error: Exception | None = None

        for client, model, used_fallback in plan:
            if started:
                # Already sent bytes to the client; switching provider now would
                # splice two answers together.
                break
            try:
                async for chunk in client.stream(
                    messages,
                    model=model,
                    tier=tier,
                    purpose=purpose,
                    temperature=temperature,
                    max_tokens=max_tokens,
                ):
                    started = True
                    if used_fallback:
                        chunk = LLMChunk(
                            delta=chunk.delta,
                            model=chunk.model,
                            provider=chunk.provider,
                            finish_reason=chunk.finish_reason,
                        )
                    yield chunk
            except LLMBadRequest:
                raise
            except LLMUnavailable as exc:
                self.breakers.failure(client.provider)
                last_error = exc
                continue
            else:
                self.breakers.success(client.provider)
                return

        if last_error is not None and not started:
            raise LLMUnavailable(f"all llm providers failed: {last_error}") from last_error

    async def aclose(self) -> None:
        await self.primary.aclose()
        if self.fallback is not None:
            await self.fallback.aclose()

    def cost_of(self, result: LLMResult) -> float:
        return float(cost_usd(result.provider, result.model, result.usage))


def _mark_fallback(result: LLMResult) -> LLMResult:
    """Stamp a result as having come from the fallback provider.

    Worth doing explicitly: a cost report that silently blends both providers is
    impossible to reason about when someone asks why a tenant's spend doubled.
    """
    return LLMResult(
        text=result.text,
        usage=result.usage,
        model=result.model,
        provider=result.provider,
        latency_ms=result.latency_ms,
        finish_reason=result.finish_reason,
        tool_calls=result.tool_calls,
        fallback_used=True,
    )
