"""Prometheus metrics.

Deliberately small. A metric that is never queried costs memory and, worse, tempts
someone into trusting a dashboard nobody reads. These four are the ones worth
alerting on: traffic, errors, latency, and in-flight requests.

Cardinality is the thing to be careful about. `path` is always the *route template*
(`/v1/widget/session`), never the raw URL: a raw path containing a conversation id
would create a new time series per conversation and eventually take the scrape down.
"""

from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest
from prometheus_client.exposition import CONTENT_TYPE_LATEST

REGISTRY = CollectorRegistry(auto_describe=True)

REQUESTS = Counter(
    "sa_requests_total",
    "HTTP requests, by route template, method and status class.",
    ["method", "path", "status"],
    registry=REGISTRY,
)

REQUEST_LATENCY = Histogram(
    "sa_request_duration_seconds",
    "Request latency by route template.",
    ["method", "path"],
    # Buckets are in seconds and chosen around what the product promises: a widget
    # message is an interactive round trip, so anything past a second is already a
    # bad user experience worth seeing in the tail.
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
    registry=REGISTRY,
)

IN_FLIGHT = Gauge(
    "sa_requests_in_flight",
    "Requests currently being handled.",
    registry=REGISTRY,
)

RATE_LIMITED = Counter(
    "sa_rate_limited_total",
    "Requests rejected by the rate limiter, by scope.",
    ["scope"],
    registry=REGISTRY,
)


def render() -> tuple[bytes, str]:
    """Prometheus text exposition, with the content type that goes with it."""
    return generate_latest(REGISTRY), CONTENT_TYPE_LATEST
