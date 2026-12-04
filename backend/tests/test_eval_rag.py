"""Tests voor de RAG-evaluatie, met een deterministische nep-embedder."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from app.eval_rag import (
    Document,
    Question,
    Rapport,
    Treffer,
    bouw_index,
    evalueer,
    load_set,
)

WOORDEN = ("watt", "garantie", "kilo", "accu")


async def nep_embedder(teksten) -> list[list[float]]:
    return [[float(text.lower().count(woord)) for woord in WOORDEN] + [0.1] for text in teksten]


DOCUMENTEN = [
    Document("a.md", "De Zephyr 300 levert 300 watt en weegt 3,2 kilo."),
    Document("b.md", "De garantie op de accu is twee jaar."),
]


def test_index_hakt_en_vectort() -> None:
    index = asyncio.run(bouw_index(DOCUMENTEN, nep_embedder))

    assert {chunk.document for chunk in index} == {"a.md", "b.md"}
    assert all(chunk.vector for chunk in index)


def test_lege_set_geeft_lege_index() -> None:
    assert asyncio.run(bouw_index([], nep_embedder)) == []


def test_treffer_op_rang_een() -> None:
    question = Question("Hoeveel watt?", "a.md", "300 watt")

    rapport = asyncio.run(evalueer(DOCUMENTEN, [question], nep_embedder))

    assert rapport.treffers[0].rang == 1
    assert rapport.recall == 1.0
    assert rapport.mrr == 1.0


def test_treffer_op_rang_twee() -> None:
    # De vraag lijkt meer op b.md, zodat a.md op de tweede plaats komt.
    question = Question("garantie garantie kilo", "a.md", "3,2 kilo")

    rapport = asyncio.run(evalueer(DOCUMENTEN, [question], nep_embedder))

    assert rapport.treffers[0].rang == 2
    assert rapport.recall == 1.0
    assert rapport.mrr == 0.5


def test_geen_treffer() -> None:
    question = Question("Onbekend?", "a.md", "staat er niet in")

    rapport = asyncio.run(evalueer(DOCUMENTEN, [question], nep_embedder))

    assert rapport.treffers[0].rang is None
    assert rapport.recall == 0.0
    assert rapport.mrr == 0.0


def test_lege_vragenset() -> None:
    rapport = asyncio.run(evalueer(DOCUMENTEN, [], nep_embedder))

    assert rapport.treffers == ()
    assert rapport.recall == 0.0
    assert rapport.mrr == 0.0


def test_rapport_zonder_treffers() -> None:
    rapport = Rapport((), 4)

    assert rapport.recall == 0.0
    assert rapport.mrr == 0.0
    assert Treffer("x", None).geraakt is False


def test_laad_set(werkmap: Path) -> None:
    pad = werkmap / "set.json"
    pad.write_text(
        json.dumps(
            {
                "documents": [{"name": "a.md", "text": "tekst"}],
                "questions": [{"question": "vraag", "document": "a.md", "keyword": "tekst"}],
            }
        ),
        encoding="utf-8",
    )

    documents, questions = load_set(pad)

    assert documents[0].name == "a.md"
    assert questions[0].keyword == "tekst"


def test_echte_set_is_geldig() -> None:
    pad = Path(__file__).resolve().parent.parent / "eval" / "rag_set.json"

    documents, questions = load_set(pad)

    assert len(documents) >= 5
    assert len(questions) >= 15
    namen = {document.name for document in documents}
    assert all(question.document in namen for question in questions)
