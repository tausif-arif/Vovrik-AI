"""Tracing.

Two backends behind one tiny class:

- `LangfuseTracer` - used whenever LANGFUSE keys are set. The same code works
  against a self-hosted OSS Langfuse (zero cost) or the free cloud tier, because
  both speak the same API at a configurable host.
- `NoopTracer`    - used when keys are absent, so a developer never needs an
  observability account to run the app.

Trace *records* are written to our own `trace` table regardless of backend.
Langfuse is a mirror for humans; Postgres is the system of record for the admin
viewer, the eval harness and cost reports. That is why unconfigured tracing
degrades to "less pretty logs" rather than "no trace history".
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Span:
    """Minimal span shape. Enough to be useful, small enough to read."""

    name: str
    input: dict[str, Any] | None = None
    output: dict[str, Any] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0


class Tracer:
    """No-op base class. Every method is safe to call."""

    def start(self, name: str, **metadata: Any) -> None:
        return None

    def generation(
        self,
        name: str,
        model: str,
        input_text: str | None = None,
        **metadata: Any,
    ) -> None:
        return None

    def record(self, span: Span) -> None:
        return None

    def external_trace_id(self) -> str | None:
        return None

    def flush(self) -> None:
        return None

    def shutdown(self) -> None:
        return None

    @property
    def backend(self) -> str:
        return "noop"


class NoopTracer(Tracer):
    """The default when observability is not configured."""


class CompositeTracer(Tracer):
    """Writes every span to Postgres, and mirrors to an optional second backend.

    Postgres is the system of record: the admin trace viewer, the eval harness and
    cost reports all read `sa_core.trace`, so a missing Langfuse account must never
    mean "no history". Langfuse is a nicer human-facing view of the same data.

    Spans are buffered rather than written inline, because the request path opens a
    dedicated session and we must not hold a connection open across an LLM stream.
    `flush()` is called once the turn's own session commits, which drains the buffer
    in that session. If the flush fails, the turn still succeeds: observability
    never breaks a customer conversation.
    """

    def __init__(self, mirror: Tracer | None = None) -> None:
        self._mirror = mirror
        self._pending: list[Span] = []

    def record(self, span: Span) -> None:
        self._pending.append(span)
        if self._mirror is not None:
            self._mirror.record(span)

    def generation(
        self,
        name: str,
        model: str,
        input_text: str | None = None,
        **metadata: Any,
    ) -> None:
        if self._mirror is not None:
            self._mirror.generation(name, model, input_text, **metadata)

    def start(self, name: str, **metadata: Any) -> None:
        if self._mirror is not None:
            self._mirror.start(name, **metadata)

    def external_trace_id(self) -> str | None:
        return self._mirror.external_trace_id() if self._mirror is not None else None

    def take_pending(self) -> list[Span]:
        """Hand the buffer to the caller so it can persist inside its own session."""
        spans, self._pending = self._pending, []
        return spans

    def discard(self, spans: list[Span]) -> None:
        """Put spans back when persistence failed, so nothing is silently lost."""
        self._pending = spans + self._pending

    def shutdown(self) -> None:
        if self._mirror is not None:
            self._mirror.shutdown()

    @property
    def backend(self) -> str:
        return f"postgres+{self._mirror.backend}" if self._mirror is not None else "postgres"


class LangfuseTracer(Tracer):
    """Wraps langfuse==4.x, which is OpenTelemetry based.

    Construction is lazy and defensive: a misconfigured or unreachable Langfuse
    must never stop the app from serving traffic, so failures during setup and
    during export are swallowed and surfaced as `backend="langfuse(broken)"` in
    the readiness check instead.
    """

    def __init__(
        self,
        public_key: str,
        secret_key: str,
        host: str,
        environment: str,
        release: str | None = None,
    ) -> None:
        from langfuse import Langfuse  # imported lazily: optional dependency

        self._client = Langfuse(
            public_key=public_key,
            secret_key=secret_key,
            base_url=host,
            environment=environment,
            release=release,
            tracing_enabled=True,
        )
        self._healthy = True

    def start(self, name: str, **metadata: Any) -> None:
        try:
            self._client.start_observation(name=name, input=metadata or None)
        except Exception:
            self._healthy = False

    def generation(
        self,
        name: str,
        model: str,
        input_text: str | None = None,
        **metadata: Any,
    ) -> None:
        try:
            self._client.start_observation(
                name=name,
                type="generation",
                model=model,
                input=input_text,
                model_parameters={"metadata": metadata} if metadata else None,
            )
        except Exception:
            self._healthy = False

    def record(self, span: Span) -> None:
        try:
            self._client.start_observation(
                name=span.name,
                input=span.input,
                output=span.output,
                model=span.metadata.get("model"),
                usage_details={
                    "input": span.tokens_in,
                    "output": span.tokens_out,
                    "total": span.tokens_in + span.tokens_out,
                },
                total_cost=span.cost_usd,
            )
        except Exception:
            self._healthy = False

    def external_trace_id(self) -> str | None:
        try:
            return self._client.get_current_trace_id()
        except Exception:
            return None

    def flush(self) -> None:
        try:
            self._client.flush()
        except Exception:
            self._healthy = False

    def shutdown(self) -> None:
        try:
            self._client.shutdown()
        except Exception:
            self._healthy = False

    @property
    def backend(self) -> str:
        return "langfuse" if self._healthy else "langfuse(broken)"


def build_tracer(
    public_key: str | None,
    secret_key: str | None,
    host: str,
    environment: str,
    release: str | None = None,
) -> Tracer:
    # Postgres is always the system of record. Langfuse, when configured, is a
    # mirror for humans on top of it.
    mirror: Tracer | None = None
    if public_key and secret_key:
        try:
            mirror = LangfuseTracer(public_key, secret_key, host, environment, release)
        except Exception:
            # Tracing is never worth failing startup over.
            mirror = None
    return CompositeTracer(mirror)


@contextmanager
def span(tracer: Tracer, name: str, **metadata: Any) -> Iterator[Span]:
    """`with span(tracer, "search_catalog") as s: ... s.output = {...}`"""
    record = Span(name=name, metadata=metadata)
    tracer.start(name, **metadata)
    try:
        yield record
    finally:
        tracer.record(record)
