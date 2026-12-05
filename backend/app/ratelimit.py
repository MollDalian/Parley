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
        eerste = forwarded.split(",")[0].strip()
        if eerste:
            return eerste
    return request.client.host if request.client else "onbekend"


async def begrens(request: Request) -> None:
    _tel(client_key(request))


async def begrens_sleutelcontrole(request: Request) -> None:
    """Own counter, so checking keys does not eat into the chat limit."""
    _tel(f"sleutel:{client_key(request)}")


def _tel(key: str) -> None:
    limiet = settings.rate_limit_per_minute
    if limiet <= 0:
        return

    nu = time.monotonic()
    timestamps = _history[key]

    while timestamps and nu - timestamps[0] > WINDOW_SECONDS:
        timestamps.popleft()

    if len(timestamps) >= limiet:
        raise HTTPException(
            status_code=429,
            detail="Te veel verzoeken. Probeer het over een minuut opnieuw.",
            headers={"Retry-After": str(WINDOW_SECONDS)},
        )

    timestamps.append(nu)
