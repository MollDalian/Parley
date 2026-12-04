"""Evaluatie van de retrieval: recall@k en MRR op een vaste vragenset."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from .chunking import split_into_chunks
from .search import cosine

Embedder = Callable[[Sequence[str]], Awaitable[list[list[float]]]]


@dataclass(frozen=True)
class Document:
    name: str
    text: str


@dataclass(frozen=True)
class Question:
    question: str
    document: str
    keyword: str


@dataclass(frozen=True)
class Chunk:
    document: str
    position: int
    text: str
    vector: tuple[float, ...]


@dataclass(frozen=True)
class Treffer:
    question: str
    rang: int | None

    @property
    def geraakt(self) -> bool:
        return self.rang is not None


@dataclass(frozen=True)
class Rapport:
    treffers: tuple[Treffer, ...]
    k: int

    @property
    def recall(self) -> float:
        """Deel van de vragen waarvan het juiste fragment in de top-k staat."""
        if not self.treffers:
            return 0.0
        return sum(1 for treffer in self.treffers if treffer.geraakt) / len(self.treffers)

    @property
    def mrr(self) -> float:
        """Mean reciprocal rank: 1.0 als het juiste fragment steeds bovenaan staat."""
        if not self.treffers:
            return 0.0
        scores = [1 / treffer.rang for treffer in self.treffers if treffer.rang]
        return sum(scores) / len(self.treffers)


async def bouw_index(documents: Sequence[Document], embedder: Embedder) -> list[Chunk]:
    teksten: list[str] = []
    herkomst: list[tuple[str, int]] = []
    for document in documents:
        for position, chunk in enumerate(split_into_chunks(document.text)):
            teksten.append(chunk)
            herkomst.append((document.name, position))

    if not teksten:
        return []

    vectoren = await embedder(teksten)
    return [
        Chunk(name, position, text, tuple(vector))
        for (name, position), text, vector in zip(herkomst, teksten, vectoren, strict=True)
    ]


async def evalueer(
    documents: Sequence[Document],
    questions: Sequence[Question],
    embedder: Embedder,
    *,
    k: int = 4,
) -> Rapport:
    index = await bouw_index(documents, embedder)
    query_vectoren = (
        await embedder([question.question for question in questions]) if questions else []
    )

    treffers: list[Treffer] = []
    for question, query_vector in zip(questions, query_vectoren, strict=True):
        gerangschikt = sorted(
            ((cosine(query_vector, chunk.vector), chunk) for chunk in index),
            key=lambda paar: paar[0],
            reverse=True,
        )
        rang: int | None = None
        for position, (_, chunk) in enumerate(gerangschikt[:k], start=1):
            if (
                chunk.document == question.document
                and question.keyword.lower() in chunk.text.lower()
            ):
                rang = position
                break
        treffers.append(Treffer(question.question, rang))

    return Rapport(tuple(treffers), k)


def load_set(pad: Path) -> tuple[list[Document], list[Question]]:
    data = json.loads(pad.read_text(encoding="utf-8"))
    documents = [Document(item["name"], item["text"]) for item in data["documents"]]
    questions = [
        Question(item["question"], item["document"], item["keyword"]) for item in data["questions"]
    ]
    return documents, questions
