"""KV store and rate limiter behaviour, without a database or Redis."""

from __future__ import annotations

import asyncio

import pytest

from app.integrations.kv import MemoryKvStore, RateLimiter, build_kv_store


@pytest.mark.asyncio
async def test_set_and_get(kv: MemoryKvStore) -> None:
    await kv.set("a", "1")
    assert await kv.get("a") == "1"


@pytest.mark.asyncio
async def test_get_missing_key_returns_none(kv: MemoryKvStore) -> None:
    assert await kv.get("absent") is None


@pytest.mark.asyncio
async def test_delete(kv: MemoryKvStore) -> None:
    await kv.set("a", "1")
    await kv.delete("a")
    assert await kv.get("a") is None


@pytest.mark.asyncio
async def test_ttl_expires(kv: MemoryKvStore) -> None:
    """Real expiry, so the limiter cannot hand out stale quota."""
    await kv.set("a", "1", ttl_seconds=1)
    assert await kv.get("a") == "1"
    await asyncio.sleep(1.05)
    assert await kv.get("a") is None


@pytest.mark.asyncio
async def test_incr_counts_up(kv: MemoryKvStore) -> None:
    assert await kv.incr_with_ttl("c", 60) == 1
    assert await kv.incr_with_ttl("c", 60) == 2
    assert await kv.incr_with_ttl("c", 60) == 3


@pytest.mark.asyncio
async def test_incr_creates_the_window_once(kv: MemoryKvStore) -> None:
    """The second call must not extend the TTL.

    If it did, a client sending one request a minute would never be limited,
    which turns a rate limit into a suggestion.
    """
    assert await kv.incr_with_ttl("c", 1) == 1
    await asyncio.sleep(0.6)
    await kv.incr_with_ttl("c", 1)
    await asyncio.sleep(0.6)
    # The window from the first increment has expired, so we are back to 1.
    assert await kv.incr_with_ttl("c", 1) == 1


@pytest.mark.asyncio
async def test_incr_is_atomic_under_concurrency(kv: MemoryKvStore) -> None:
    """No lost updates.

    Fifty concurrent increments must produce exactly 50, not something less.
    """
    results = await asyncio.gather(*(kv.incr_with_ttl("c", 60) for _ in range(50)))
    assert sorted(results) == list(range(1, 51))


@pytest.mark.asyncio
async def test_build_kv_store_picks_memory_without_a_url() -> None:
    store = build_kv_store(None)
    assert store.backend == "memory"
    await store.close()


def test_build_kv_store_picks_redis_when_configured() -> None:
    store = build_kv_store("redis://localhost:6379/0")
    assert store.backend == "redis"


@pytest.mark.asyncio
async def test_limiter_allows_up_to_the_limit(kv: MemoryKvStore) -> None:
    limiter = RateLimiter(kv, window_seconds=60)
    for _ in range(3):
        allowed, _count, _retry = await limiter.check("b", 3)
        assert allowed
    allowed, count, retry = await limiter.check("b", 3)
    assert not allowed
    assert count == 4
    assert retry == 60


@pytest.mark.asyncio
async def test_limiter_buckets_are_independent(kv: MemoryKvStore) -> None:
    limiter = RateLimiter(kv, window_seconds=60)
    assert (await limiter.check("tenant-a", 1))[0]
    assert not (await limiter.check("tenant-a", 1))[0]
    # One tenant exhausting its limit must not affect another.
    assert (await limiter.check("tenant-b", 1))[0]


@pytest.mark.asyncio
async def test_limiter_fails_open_when_the_store_breaks(kv: MemoryKvStore) -> None:
    """Availability over strictness.

    If the store is unreachable we would rather absorb the traffic than take the
    product down, and the bypass is counted so it is visible.
    """
    limiter = RateLimiter(kv, window_seconds=60)

    async def broken(*_args, **_kwargs) -> int:
        raise ConnectionError("redis is gone")

    kv.incr_with_ttl = broken  # type: ignore[method-assign]
    allowed, _count, _retry = await limiter.check("b", 1)
    assert allowed
    assert limiter.bypass_count == 1
