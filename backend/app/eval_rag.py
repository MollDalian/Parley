"""Retrieval evaluation: recall@k and MRR on a fixed question set."""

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
class QuestionResult:
    question: str
    rank: int | None

    @property
    def found(self) -> bool:
        return self.rank is not None


@dataclass(frozen=True)
class Report:
    results: tuple[QuestionResult, ...]
    k: int

    @property
    def recall(self) -> float:
        """Share of questions whose expected chunk is in the top-k."""
        if not self.results:
            return 0.0
        return sum(1 for result in self.results if result.found) / len(self.results)

    @property
    def mrr(self) -> float:
        """Mean reciprocal rank: 1.0 when the expected chunk is always first."""
        if not self.results:
            return 0.0
        scores = [1 / result.rank for result in self.results if result.rank]
        return sum(scores) / len(self.results)


async def build_index(documents: Sequence[Document], embedder: Embedder) -> list[Chunk]:
    texts: list[str] = []
    origins: list[tuple[str, int]] = []
    for document in documents:
        for position, chunk in enumerate(split_into_chunks(document.text)):
            texts.append(chunk)
            origins.append((document.name, position))

    if not texts:
        return []

    vectors = await embedder(texts)
    return [
        Chunk(name, position, text, tuple(vector))
        for (name, position), text, vector in zip(origins, texts, vectors, strict=True)
    ]


async def evaluate(
    documents: Sequence[Document],
    questions: Sequence[Question],
    embedder: Embedder,
    *,
    k: int = 4,
) -> Report:
    index = await build_index(documents, embedder)
    query_vectors = (
        await embedder([question.question for question in questions]) if questions else []
    )

    results: list[QuestionResult] = []
    for question, query_vector in zip(questions, query_vectors, strict=True):
        ranked = sorted(
            ((cosine(query_vector, chunk.vector), chunk) for chunk in index),
            key=lambda pair: pair[0],
            reverse=True,
        )
        rank: int | None = None
        for position, (_, chunk) in enumerate(ranked[:k], start=1):
            if (
                chunk.document == question.document
                and question.keyword.lower() in chunk.text.lower()
            ):
                rank = position
                break
        results.append(QuestionResult(question.question, rank))

    return Report(tuple(results), k)


def load_set(path: Path) -> tuple[list[Document], list[Question]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    documents = [Document(item["name"], item["text"]) for item in data["documents"]]
    questions = [
        Question(item["question"], item["document"], item["keyword"]) for item in data["questions"]
    ]
    return documents, questions
