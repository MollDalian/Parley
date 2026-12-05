"""Tests for the RAG evaluation, with a deterministic fake embedder."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from app.chunking import split_into_chunks
from app.eval_rag import (
    Document,
    Question,
    QuestionResult,
    Report,
    build_index,
    evaluate,
    load_set,
)

WORDS = ("watt", "warranty", "kilo", "battery")


async def fake_embedder(texts) -> list[list[float]]:
    return [[float(text.lower().count(word)) for word in WORDS] + [0.1] for text in texts]


DOCUMENTS = [
    Document("a.md", "The Zephyr 300 delivers 300 watts and weighs 3.2 kilos."),
    Document("b.md", "The warranty on the battery is two years."),
]


def test_index_chunks_and_embeds() -> None:
    index = asyncio.run(build_index(DOCUMENTS, fake_embedder))

    assert {chunk.document for chunk in index} == {"a.md", "b.md"}
    assert all(chunk.vector for chunk in index)


def test_empty_set_gives_empty_index() -> None:
    assert asyncio.run(build_index([], fake_embedder)) == []


def test_hit_at_rank_one() -> None:
    question = Question("How many watts?", "a.md", "300 watts")

    report = asyncio.run(evaluate(DOCUMENTS, [question], fake_embedder))

    assert report.results[0].rank == 1
    assert report.recall == 1.0
    assert report.mrr == 1.0


def test_hit_at_rank_two() -> None:
    # The question resembles b.md more, so a.md ends up in second place.
    question = Question("warranty warranty kilo", "a.md", "3.2 kilos")

    report = asyncio.run(evaluate(DOCUMENTS, [question], fake_embedder))

    assert report.results[0].rank == 2
    assert report.recall == 1.0
    assert report.mrr == 0.5


def test_no_hit() -> None:
    question = Question("Unknown?", "a.md", "not in there")

    report = asyncio.run(evaluate(DOCUMENTS, [question], fake_embedder))

    assert report.results[0].rank is None
    assert report.recall == 0.0
    assert report.mrr == 0.0


def test_empty_question_set() -> None:
    report = asyncio.run(evaluate(DOCUMENTS, [], fake_embedder))

    assert report.results == ()
    assert report.recall == 0.0
    assert report.mrr == 0.0


def test_report_without_hits() -> None:
    report = Report((), 4)

    assert report.recall == 0.0
    assert report.mrr == 0.0
    assert QuestionResult("x", None).found is False


def test_load_set(work_dir: Path) -> None:
    path = work_dir / "set.json"
    path.write_text(
        json.dumps(
            {
                "documents": [{"name": "a.md", "text": "text"}],
                "questions": [{"question": "question", "document": "a.md", "keyword": "text"}],
            }
        ),
        encoding="utf-8",
    )

    documents, questions = load_set(path)

    assert documents[0].name == "a.md"
    assert questions[0].keyword == "text"


def test_real_set_is_valid() -> None:
    path = Path(__file__).resolve().parent.parent / "eval" / "rag_set.json"

    documents, questions = load_set(path)

    assert len(documents) >= 5
    assert len(questions) >= 15
    names = {document.name for document in documents}
    assert all(question.document in names for question in questions)
    # Every expected excerpt must occur in a chunk of its document.
    chunks = {document.name: split_into_chunks(document.text) for document in documents}
    for question in questions:
        assert any(question.keyword.lower() in c.lower() for c in chunks[question.document])
