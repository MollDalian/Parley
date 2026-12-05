"""Text search: cosine similarity over the stored vectors."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from typing import Protocol, TypeVar


class HasVector(Protocol):
    position: int
    content: str
    embedding: str


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    counter = sum(x * y for x, y in zip(a, b, strict=True))
    denominator = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    if denominator == 0.0:
        return 0.0
    return counter / denominator


def as_vector(chunk: HasVector) -> list[float]:
    try:
        value = json.loads(chunk.embedding)
    except ValueError:
        return []
    if not isinstance(value, list):
        return []
    return [float(item) for item in value]


Chunk = TypeVar("Chunk", bound=HasVector)


def rank_chunks(
    query: Sequence[float],
    chunks: Sequence[Chunk],
    *,
    count: int = 4,
) -> list[Chunk]:
    """Return the best matching chunks, sorted by similarity."""
    scores: list[tuple[float, Chunk]] = []
    for chunk in chunks:
        vector = as_vector(chunk)
        if vector:
            scores.append((cosine(query, vector), chunk))
    scores.sort(key=lambda pair: pair[0], reverse=True)
    return [chunk for _, chunk in scores[:count]]
