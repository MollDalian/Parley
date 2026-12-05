"""Simple per-client rate limiting, in memory.

Enough for a demo on one instance: no Redis, no extra service.
With several workers or servers this should move to Redis.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from .config import settings

WINDOW_SECONDS = 60

_history: dict[str, deque[float]] = defaultdict(deque)


def reset() -> None:
    """Clear the counters; handy in tests."""
    _history.clear()


def client_key(request: Request) -> str:
    """Behind a proxy, X-Forwarded-For is the real client."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    return request.client.host if request.client else "unknown"


async def enforce_rate_limit(request: Request) -> None:
    _count(client_key(request))


async def enforce_key_check_limit(request: Request) -> None:
    """Own counter, so checking keys does not eat into the chat limit."""
    _count(f"key:{client_key(request)}")


def _count(key: str) -> None:
    limit = settings.rate_limit_per_minute
    if limit <= 0:
        return

    now = time.monotonic()
    timestamps = _history[key]

    while timestamps and now - timestamps[0] > WINDOW_SECONDS:
        timestamps.popleft()

    if len(timestamps) >= limit:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Try again in a minute.",
            headers={"Retry-After": str(WINDOW_SECONDS)},
        )

    timestamps.append(now)
