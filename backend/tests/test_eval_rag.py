"""Tests voor de RAG-evaluatie, met een deterministische nep-embedder."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from app.eval_rag import (
    Document,
    Rapport,
    Treffer,
    Vraag,
    bouw_index,
    evalueer,
    laad_set,
)

WOORDEN = ("watt", "garantie", "kilo", "accu")


async def nep_embedder(teksten) -> list[list[float]]:
    return [[float(tekst.lower().count(woord)) for woord in WOORDEN] + [0.1] for tekst in teksten]


DOCUMENTEN = [
    Document("a.md", "De Zephyr 300 levert 300 watt en weegt 3,2 kilo."),
    Document("b.md", "De garantie op de accu is twee jaar."),
]


def test_index_hakt_en_vectort() -> None:
    index = asyncio.run(bouw_index(DOCUMENTEN, nep_embedder))

    assert {stuk.document for stuk in index} == {"a.md", "b.md"}
    assert all(stuk.vector for stuk in index)


def test_lege_set_geeft_lege_index() -> None:
    assert asyncio.run(bouw_index([], nep_embedder)) == []


def test_treffer_op_rang_een() -> None:
    vraag = Vraag("Hoeveel watt?", "a.md", "300 watt")

    rapport = asyncio.run(evalueer(DOCUMENTEN, [vraag], nep_embedder))

    assert rapport.treffers[0].rang == 1
    assert rapport.recall == 1.0
    assert rapport.mrr == 1.0


def test_treffer_op_rang_twee() -> None:
    # De vraag lijkt meer op b.md, zodat a.md op de tweede plaats komt.
    vraag = Vraag("garantie garantie kilo", "a.md", "3,2 kilo")

    rapport = asyncio.run(evalueer(DOCUMENTEN, [vraag], nep_embedder))

    assert rapport.treffers[0].rang == 2
    assert rapport.recall == 1.0
    assert rapport.mrr == 0.5


def test_geen_treffer() -> None:
    vraag = Vraag("Onbekend?", "a.md", "staat er niet in")

    rapport = asyncio.run(evalueer(DOCUMENTEN, [vraag], nep_embedder))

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

    documenten, vragen = laad_set(pad)

    assert documenten[0].naam == "a.md"
    assert vragen[0].keyword == "tekst"


def test_echte_set_is_geldig() -> None:
    pad = Path(__file__).resolve().parent.parent / "eval" / "rag_set.json"

    documenten, vragen = laad_set(pad)

    assert len(documenten) >= 5
    assert len(vragen) >= 15
    namen = {document.naam for document in documenten}
    assert all(vraag.document in namen for vraag in vragen)
