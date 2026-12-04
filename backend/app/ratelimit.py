"""Eenvoudige rate limiting per client, in het geheugen.

Genoeg voor een demo op één instantie: geen Redis, geen extra dienst.
Bij meerdere workers of servers zou dit naar Redis moeten.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from .config import settings

WINDOW_SECONDS = 60

_history: dict[str, deque[float]] = defaultdict(deque)


def reset() -> None:
    """Leegt de tellers; handig in tests."""
    _history.clear()


def client_key(request: Request) -> str:
    """Achter een proxy is X-Forwarded-For de echte client."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        eerste = forwarded.split(",")[0].strip()
        if eerste:
            return eerste
    return request.client.host if request.client else "onbekend"


async def begrens(request: Request) -> None:
    limiet = settings.rate_limit_per_minute
    if limiet <= 0:
        return

    nu = time.monotonic()
    key = client_key(request)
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
