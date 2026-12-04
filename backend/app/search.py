"""Tekst zoeken: cosine-similariteit over de opgeslagen vectoren."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from typing import Protocol, TypeVar


class MetVector(Protocol):
    position: int
    content: str
    embedding: str


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    counter = sum(x * y for x, y in zip(a, b, strict=True))
    noemer = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    if noemer == 0.0:
        return 0.0
    return counter / noemer


def as_vector(chunk: MetVector) -> list[float]:
    try:
        waarde = json.loads(chunk.embedding)
    except ValueError:
        return []
    if not isinstance(waarde, list):
        return []
    return [float(item) for item in waarde]


Chunk = TypeVar("Chunk", bound=MetVector)


def rangschik(
    query: Sequence[float],
    chunks: Sequence[Chunk],
    *,
    aantal: int = 4,
) -> list[Chunk]:
    """Geeft de best passende stukken, gesorteerd op similarity."""
    scores: list[tuple[float, Chunk]] = []
    for chunk in chunks:
        vector = as_vector(chunk)
        if vector:
            scores.append((cosine(query, vector), chunk))
    scores.sort(key=lambda paar: paar[0], reverse=True)
    return [chunk for _, chunk in scores[:aantal]]
