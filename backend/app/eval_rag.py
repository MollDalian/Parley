"""Evaluatie van de retrieval: recall@k en MRR op een vaste vragenset."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from .chunking import hak_in_stukken
from .search import cosine

Embedder = Callable[[Sequence[str]], Awaitable[list[list[float]]]]


@dataclass(frozen=True)
class Document:
    naam: str
    tekst: str


@dataclass(frozen=True)
class Vraag:
    vraag: str
    document: str
    keyword: str


@dataclass(frozen=True)
class Stuk:
    document: str
    positie: int
    tekst: str
    vector: tuple[float, ...]


@dataclass(frozen=True)
class Treffer:
    vraag: str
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


async def bouw_index(documenten: Sequence[Document], embedder: Embedder) -> list[Stuk]:
    teksten: list[str] = []
    herkomst: list[tuple[str, int]] = []
    for document in documenten:
        for positie, stuk in enumerate(hak_in_stukken(document.tekst)):
            teksten.append(stuk)
            herkomst.append((document.naam, positie))

    if not teksten:
        return []

    vectoren = await embedder(teksten)
    return [
        Stuk(naam, positie, tekst, tuple(vector))
        for (naam, positie), tekst, vector in zip(herkomst, teksten, vectoren, strict=True)
    ]


async def evalueer(
    documenten: Sequence[Document],
    vragen: Sequence[Vraag],
    embedder: Embedder,
    *,
    k: int = 4,
) -> Rapport:
    index = await bouw_index(documenten, embedder)
    query_vectoren = await embedder([vraag.vraag for vraag in vragen]) if vragen else []

    treffers: list[Treffer] = []
    for vraag, query_vector in zip(vragen, query_vectoren, strict=True):
        gerangschikt = sorted(
            ((cosine(query_vector, stuk.vector), stuk) for stuk in index),
            key=lambda paar: paar[0],
            reverse=True,
        )
        rang: int | None = None
        for positie, (_, stuk) in enumerate(gerangschikt[:k], start=1):
            if stuk.document == vraag.document and vraag.keyword.lower() in stuk.tekst.lower():
                rang = positie
                break
        treffers.append(Treffer(vraag.vraag, rang))

    return Rapport(tuple(treffers), k)


def laad_set(pad: Path) -> tuple[list[Document], list[Vraag]]:
    data = json.loads(pad.read_text(encoding="utf-8"))
    documenten = [Document(item["name"], item["text"]) for item in data["documents"]]
    vragen = [
        Vraag(item["question"], item["document"], item["keyword"]) for item in data["questions"]
    ]
    return documenten, vragen
