"""Tekst zoeken: cosine-similariteit over de opgeslagen vectoren."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from typing import Protocol, TypeVar


class MetVector(Protocol):
    positie: int
    inhoud: str
    embedding: str


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    teller = sum(x * y for x, y in zip(a, b, strict=True))
    noemer = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    if noemer == 0.0:
        return 0.0
    return teller / noemer


def als_vector(stuk: MetVector) -> list[float]:
    try:
        waarde = json.loads(stuk.embedding)
    except ValueError:
        return []
    if not isinstance(waarde, list):
        return []
    return [float(item) for item in waarde]


Stuk = TypeVar("Stuk", bound=MetVector)


def rangschik(
    query: Sequence[float],
    stukken: Sequence[Stuk],
    *,
    aantal: int = 4,
) -> list[Stuk]:
    """Geeft de best passende stukken, gesorteerd op similarity."""
    scores: list[tuple[float, Stuk]] = []
    for stuk in stukken:
        vector = als_vector(stuk)
        if vector:
            scores.append((cosine(query, vector), stuk))
    scores.sort(key=lambda paar: paar[0], reverse=True)
    return [stuk for _, stuk in scores[:aantal]]
