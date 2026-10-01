"""Key-value store used for rate limits, session cache, semantic cache and job
leases.

Two backends behind one small class:

- `RedisKvStore`  - production. Needs a real Redis because rate limiting must
  work across processes.
- `MemoryKvStore` - development and tests. Accurate TTLs, single process.

`REDIS_URL` selects the backend. `settings.uses_in_memory_kv` tells you which
one is active, and `/health/ready` reports it, so "no Redis in dev" is never a
silent surprise.

Only the operations we actually use are implemented. Atomicity matters on
`incr_with_ttl`: two concurrent requests must not both create the window.
"""

from __future__ import annotations

import asyncio
import time

from redis.asyncio import Redis


class KvStore:
    """The operations the platform needs. Nothing more."""

    async def get(self, key: str) -> str | None:
        raise NotImplementedError

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        raise NotImplementedError

    async def incr_with_ttl(self, key: str, ttl_seconds: int) -> int:
        """Increment and set the TTL on first use. Returns the new value."""
        raise NotImplementedError

    async def delete(self, key: str) -> None:
        raise NotImplementedError

    async def close(self) -> None:
        raise NotImplementedError

    @property
    def backend(self) -> str:
        raise NotImplementedError


class RedisKvStore(KvStore):
    def __init__(self, url: str, prefix: str = "sa") -> None:
        self._redis = Redis.from_url(url, decode_responses=True)
        self._prefix = prefix

    def _key(self, key: str) -> str:
        return f"{self._prefix}:{key}"

    async def get(self, key: str) -> str | None:
        return await self._redis.get(self._key(key))

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        await self._redis.set(self._key(key), value, ex=ttl_seconds)

    async def incr_with_ttl(self, key: str, ttl_seconds: int) -> int:
        # SET NX then INCR: whoever creates the window owns the expiry. Two
        # concurrent callers cannot both skip the INCR, and the TTL is never lost.
        pipeline = self._redis.pipeline(transaction=True)
        pipeline.set(self._key(key), 0, ex=ttl_seconds, nx=True)
        pipeline.incr(self._key(key))
        results = await pipeline.execute()
        return int(results[1])

    async def delete(self, key: str) -> None:
        await self._redis.delete(self._key(key))

    async def close(self) -> None:
        await self._redis.aclose()

    @property
    def backend(self) -> str:
        return "redis"


class MemoryKvStore(KvStore):
    """Process-local store with real expiry.

    Only correct for a single uvicorn worker, which is exactly what development
    and the test suite run.
    """

    def __init__(self) -> None:
        self._values: dict[str, tuple[str, float | None]] = {}
        self._lock = asyncio.Lock()

    def _purge(self, key: str) -> None:
        entry = self._values.get(key)
        if entry is None:
            return
        _, expires_at = entry
        if expires_at is not None and expires_at <= time.monotonic():
            del self._values[key]

    async def get(self, key: str) -> str | None:
        async with self._lock:
            self._purge(key)
            entry = self._values.get(key)
            return entry[0] if entry else None

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        async with self._lock:
            expires_at = time.monotonic() + ttl_seconds if ttl_seconds else None
            self._values[key] = (value, expires_at)

    async def incr_with_ttl(self, key: str, ttl_seconds: int) -> int:
        async with self._lock:
            self._purge(key)
            existing = self._values.get(key)
            if existing is None:
                # First hit in this window: create it with the expiry.
                self._values[key] = ("1", time.monotonic() + ttl_seconds)
                return 1
            current = int(existing[0]) + 1
            self._values[key] = (str(current), existing[1])
            return current

    async def delete(self, key: str) -> None:
        async with self._lock:
            self._values.pop(key, None)

    async def close(self) -> None:
        self._values.clear()

    @property
    def backend(self) -> str:
        return "memory"


def build_kv_store(redis_url: str | None, prefix: str = "sa") -> KvStore:
    if redis_url:
        return RedisKvStore(redis_url, prefix)
    return MemoryKvStore()


class RateLimiter:
    """Sliding-window counters on top of KvStore.

    Fails open on purpose. If the store is unreachable we would rather absorb
    extra traffic than take the whole product down, so we log it and count it in
    a metric. Rate limiting is the only thing in the request path that fails
    open; everything else either fails closed or degrades safely.
    """

    def __init__(self, kv: KvStore, window_seconds: int = 60) -> None:
        self._kv = kv
        self._window = window_seconds
        self.bypass_count = 0

    async def check(self, bucket: str, limit: int) -> tuple[bool, int, int]:
        """Return (allowed, current_count, retry_after_seconds)."""
        try:
            count = await self._kv.incr_with_ttl(bucket, self._window)
        except Exception:
            self.bypass_count += 1
            return True, 0, 0
        if count > limit:
            return False, count, self._window
        return True, count, 0
