"""Tests voor documenten, chunks, embeddings en retrieval."""

from __future__ import annotations

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app import repository
from app.chunking import split_into_chunks
from app.embeddings import EmbeddingError, embed
from app.search import as_vector, cosine, rangschik
from conftest import FakeOllama, use_settings

TEKST = "FastAPI is een webframework. " * 60


# ---------------------------------------------------------------- chunking


def test_korte_tekst_is_een_stuk() -> None:
    assert split_into_chunks("Hallo wereld") == ["Hallo wereld"]


def test_lege_tekst_geeft_geen_stukken() -> None:
    assert split_into_chunks("   \n\n ") == []


def test_lange_tekst_wordt_gesplitst() -> None:
    chunks = split_into_chunks(TEKST, size=200, overlap=20)

    assert len(chunks) > 1
    assert all(len(chunk) <= 201 for chunk in chunks)
    assert "FastAPI" in chunks[0]


def test_ongeldige_instellingen() -> None:
    with pytest.raises(ValueError):
        split_into_chunks("tekst", size=0)
    with pytest.raises(ValueError):
        split_into_chunks("tekst", size=100, overlap=100)


# ---------------------------------------------------------------- zoeken


def test_cosine_met_zichzelf() -> None:
    assert cosine([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)


def test_cosine_met_nulvector_of_andere_lengte() -> None:
    assert cosine([0.0, 0.0], [1.0, 0.0]) == 0.0
    assert cosine([1.0], [1.0, 2.0]) == 0.0
    assert cosine([], []) == 0.0


class Chunk:
    def __init__(self, position: int, content: str, vector: object) -> None:
        self.position = position
        self.content = content
        self.embedding = vector if isinstance(vector, str) else json.dumps(vector)


def test_als_vector_negeert_kapotte_json() -> None:
    assert as_vector(Chunk(0, "x", "geen json")) == []
    assert as_vector(Chunk(0, "x", '{"a": 1}')) == []


def test_rangschik_kiest_de_beste_en_respecteert_aantal() -> None:
    chunks = [
        Chunk(0, "dichtbij", [1.0, 0.0]),
        Chunk(1, "verder", [0.0, 1.0]),
        Chunk(2, "kapot", "geen json"),
    ]

    beste = rangschik([1.0, 0.0], chunks, aantal=1)

    assert [chunk.content for chunk in beste] == ["dichtbij"]


# ---------------------------------------------------------------- embeddings


def test_embed_geeft_vectoren(fake_ollama: FakeOllama) -> None:
    vectoren = asyncio.run(embed(["kort", "iets langer"]))

    assert len(vectoren) == 2
    assert len(vectoren[0]) == 3


def test_embed_zonder_teksten_is_leeg() -> None:
    assert asyncio.run(embed([])) == []


def test_embed_meldt_ontbrekend_model(fake_ollama: FakeOllama) -> None:
    fake_ollama.embed_status = 404

    with pytest.raises(EmbeddingError) as info:
        asyncio.run(embed(["tekst"]))

    assert "ollama pull" in str(info.value)


def test_embed_meldt_serverfout(fake_ollama: FakeOllama) -> None:
    fake_ollama.embed_status = 500

    with pytest.raises(EmbeddingError):
        asyncio.run(embed(["tekst"]))


def test_embed_meldt_kapotte_json(fake_ollama: FakeOllama) -> None:
    fake_ollama.embed_raw = b"geen json"

    with pytest.raises(EmbeddingError) as info:
        asyncio.run(embed(["tekst"]))

    assert "geldige JSON" in str(info.value)


def test_embed_meldt_verkeerd_aantal(fake_ollama: FakeOllama) -> None:
    fake_ollama.embed_tekort = True

    with pytest.raises(EmbeddingError) as info:
        asyncio.run(embed(["een", "twee"]))

    assert "onverwacht aantal" in str(info.value)


def test_embed_meldt_onbereikbare_ollama(monkeypatch) -> None:
    use_settings(monkeypatch, ollama_base_url="http://127.0.0.1:9")

    with pytest.raises(EmbeddingError) as info:
        asyncio.run(embed(["tekst"], timeout=0.5))

    assert "niet bereikbaar" in str(info.value)


# ---------------------------------------------------------------- documenten-API


def upload(client: TestClient, name: str, content: bytes) -> object:
    return client.post("/api/documents", files={"file": (name, content, "text/plain")})


def test_document_uploaden_en_teruglezen(test_client: TestClient) -> None:
    response = upload(test_client, "notitie.txt", TEKST.encode())

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "notitie.txt"
    assert data["size"] == len(TEKST.encode("utf-8"))

    lijst = test_client.get("/api/documents").json()
    assert [document["id"] for document in lijst] == [data["id"]]


def test_leeg_document_wordt_geweigerd(test_client: TestClient) -> None:
    response = upload(test_client, "leeg.txt", b"   ")

    assert response.status_code == 400


def test_embeddingfout_bij_upload(test_client: TestClient, fake_ollama: FakeOllama) -> None:
    fake_ollama.embed_status = 500

    response = upload(test_client, "x.txt", b"tekst")

    assert response.status_code == 503


def test_document_verwijderen(test_client: TestClient) -> None:
    gemaakt = upload(test_client, "weg.txt", b"iets").json()

    assert test_client.delete(f"/api/documents/{gemaakt['id']}").status_code == 204
    assert test_client.get("/api/documents").json() == []
    assert test_client.delete(f"/api/documents/{gemaakt['id']}").status_code == 404


# ---------------------------------------------------------------- RAG in de chat


def test_chat_gebruikt_documenten_en_bewaart_bronnen(
    test_client: TestClient, fake_ollama: FakeOllama
) -> None:
    upload(test_client, "notitie.txt", TEKST.encode())
    conversation = test_client.post("/api/conversations", json={}).json()

    with test_client.stream(
        "POST",
        "/api/chat",
        json={
            "conversation_id": conversation["id"],
            "messages": [{"role": "user", "content": "Wat is FastAPI?"}],
            "use_documents": True,
        },
    ) as response:
        list(response.iter_lines())

    detail = test_client.get(f"/api/conversations/{conversation['id']}").json()
    answer = detail["messages"][-1]

    assert answer["sources"], "verwacht bronnen bij het antwoord"
    assert answer["sources"][0]["document"] == "notitie.txt"
    assert "FastAPI" in answer["sources"][0]["snippet"]
    # De documenttekst moet in de prompt naar de provider zitten.
    assert fake_ollama.last_payload is not None
    assert "notitie.txt" in json.dumps(fake_ollama.last_payload)


def test_chat_zonder_documenten_werkt_normaal(test_client: TestClient) -> None:
    with test_client.stream(
        "POST",
        "/api/chat",
        json={
            "messages": [{"role": "user", "content": "Hoi"}],
            "use_documents": True,
        },
    ) as response:
        assert response.status_code == 200
        list(response.iter_lines())


def test_chat_meldt_embeddingfout(test_client: TestClient, fake_ollama: FakeOllama) -> None:
    upload(test_client, "x.txt", TEKST.encode())
    fake_ollama.embed_status = 500

    response = test_client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "Hoi"}], "use_documents": True},
    )

    assert response.status_code == 503


# ---------------------------------------------------------------- opslag


def test_documenten_in_de_repository(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            document = await repository.add_document(
                session, "test.txt", 10, [("eerste", [1.0, 0.0]), ("tweede", [0.0, 1.0])]
            )

            assert len(document.chunks) == 2
            chunks = await repository.all_chunks(session)
            assert {chunk.document.name for chunk in chunks} == {"test.txt"}

            assert await repository.delete_document(session, "bestaat-niet") is False
            assert await repository.delete_document(session, document.id) is True
            assert await repository.list_documents(session) == []

    asyncio.run(scenario())


def test_bronnen_validator_met_kapotte_json(test_client: TestClient, db_fabriek) -> None:
    """Ongeldige bronnen-JSON in de database mag de API niet laten vallen."""

    async def maak() -> str:
        async with db_fabriek() as session:
            conversation = await repository.create_conversation(session)
            await repository.add_message(session, conversation.id, "user", "Hoi")
            await repository.add_message(
                session, conversation.id, "assistant", "Hallo", sources="geen json"
            )
            return conversation.id

    gesprek_id = asyncio.run(maak())
    detail = test_client.get(f"/api/conversations/{gesprek_id}").json()

    assert detail["messages"][-1]["sources"] == []


def test_messageout_verwerkt_bronnen_in_alle_vormen() -> None:
    from app.schemas import MessageOut

    basis = {"id": "1", "role": "assistant", "content": "x", "created_at": "2026-12-04T00:00:00Z"}
    bron = {"document": "a.txt", "position": 0, "snippet": "stuk"}

    assert MessageOut(**basis, sources=None).sources == []
    assert MessageOut(**basis, sources="kapot").sources == []
    assert MessageOut(**basis, sources=json.dumps([bron])).sources[0].document == "a.txt"
    assert MessageOut(**basis, sources=[bron]).sources[0].document == "a.txt"


def test_tekst_zonder_grenzen_wordt_hard_geknipt() -> None:
    chunks = split_into_chunks("x" * 500, size=200, overlap=10)

    assert len(chunks) >= 3
    assert all(set(chunk) == {"x"} for chunk in chunks)


def test_witruimte_wordt_overgeslagen() -> None:
    text = "a" * 200 + " " * 300 + "b" * 200
    chunks = split_into_chunks(text, size=200, overlap=0)

    # Het stuk dat alleen uit spaties bestaat wordt overgeslagen.
    assert chunks[0] == "a" * 200
    assert len(chunks) == 3
    assert all(chunk and chunk == chunk.strip() for chunk in chunks)


def test_embed_in_meerdere_porties(fake_ollama: FakeOllama) -> None:
    teksten = [f"tekst {nummer}" for nummer in range(70)]

    vectoren = asyncio.run(embed(teksten))

    assert len(vectoren) == 70
