"""Tests for documents, chunks, embeddings and retrieval."""

from __future__ import annotations

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app import repository
from app.chunking import split_into_chunks
from app.embeddings import EmbeddingError, embed
from app.search import as_vector, cosine, rank_chunks
from conftest import FakeOllama, use_settings

TEXT = "FastAPI is a web framework. " * 60


# ---------------------------------------------------------------- chunking


def test_short_text_is_one_chunk() -> None:
    assert split_into_chunks("Hello world") == ["Hello world"]


def test_empty_text_gives_no_chunks() -> None:
    assert split_into_chunks("   \n\n ") == []


def test_long_text_is_split() -> None:
    chunks = split_into_chunks(TEXT, size=200, overlap=20)

    assert len(chunks) > 1
    assert all(len(chunk) <= 201 for chunk in chunks)
    assert "FastAPI" in chunks[0]


def test_invalid_settings() -> None:
    with pytest.raises(ValueError, match="size"):
        split_into_chunks("text", size=0)
    with pytest.raises(ValueError, match="overlap"):
        split_into_chunks("text", size=100, overlap=100)


# ---------------------------------------------------------------- search


def test_cosine_with_itself() -> None:
    assert cosine([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)


def test_cosine_with_zero_vector_or_other_length() -> None:
    assert cosine([0.0, 0.0], [1.0, 0.0]) == 0.0
    assert cosine([1.0], [1.0, 2.0]) == 0.0
    assert cosine([], []) == 0.0


class Chunk:
    def __init__(self, position: int, content: str, vector: object) -> None:
        self.position = position
        self.content = content
        self.embedding = vector if isinstance(vector, str) else json.dumps(vector)


def test_as_vector_ignores_broken_json() -> None:
    assert as_vector(Chunk(0, "x", "not json")) == []
    assert as_vector(Chunk(0, "x", '{"a": 1}')) == []


def test_rank_picks_best_and_respects_count() -> None:
    chunks = [
        Chunk(0, "close", [1.0, 0.0]),
        Chunk(1, "further", [0.0, 1.0]),
        Chunk(2, "broken", "not json"),
    ]

    best = rank_chunks([1.0, 0.0], chunks, count=1)

    assert [chunk.content for chunk in best] == ["close"]


# ---------------------------------------------------------------- embeddings


def test_embed_returns_vectors(fake_ollama: FakeOllama) -> None:
    vectors = asyncio.run(embed(["short", "somewhat longer"]))

    assert len(vectors) == 2
    assert len(vectors[0]) == 3


def test_embed_without_texts_is_empty() -> None:
    assert asyncio.run(embed([])) == []


def test_embed_reports_missing_model(fake_ollama: FakeOllama) -> None:
    fake_ollama.embed_status = 404

    with pytest.raises(EmbeddingError) as info:
        asyncio.run(embed(["text"]))

    assert "ollama pull" in str(info.value)


def test_embed_reports_server_error(fake_ollama: FakeOllama) -> None:
    fake_ollama.embed_status = 500

    with pytest.raises(EmbeddingError):
        asyncio.run(embed(["text"]))


def test_embed_reports_broken_json(fake_ollama: FakeOllama) -> None:
    fake_ollama.embed_raw = b"not json"

    with pytest.raises(EmbeddingError) as info:
        asyncio.run(embed(["text"]))

    assert "invalid JSON" in str(info.value)


def test_embed_reports_wrong_count(fake_ollama: FakeOllama) -> None:
    fake_ollama.embed_short = True

    with pytest.raises(EmbeddingError) as info:
        asyncio.run(embed(["one", "two"]))

    assert "unexpected number" in str(info.value)


def test_embed_reports_unreachable_ollama(monkeypatch) -> None:
    use_settings(monkeypatch, ollama_base_url="http://127.0.0.1:9")

    with pytest.raises(EmbeddingError) as info:
        asyncio.run(embed(["text"], timeout=0.5))

    assert "not reachable" in str(info.value)


# ---------------------------------------------------------------- documents API


def upload(client: TestClient, name: str, content: bytes) -> object:
    return client.post("/api/documents", files={"file": (name, content, "text/plain")})


def test_upload_and_read_document(test_client: TestClient) -> None:
    response = upload(test_client, "note.txt", TEXT.encode())

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "note.txt"
    assert data["size"] == len(TEXT.encode("utf-8"))

    listing = test_client.get("/api/documents").json()
    assert [document["id"] for document in listing] == [data["id"]]


def test_empty_document_is_rejected(test_client: TestClient) -> None:
    response = upload(test_client, "empty.txt", b"   ")

    assert response.status_code == 400


def test_embedding_error_on_upload(test_client: TestClient, fake_ollama: FakeOllama) -> None:
    fake_ollama.embed_status = 500

    response = upload(test_client, "x.txt", b"text")

    assert response.status_code == 503


def test_delete_document(test_client: TestClient) -> None:
    created = upload(test_client, "gone.txt", b"something").json()

    assert test_client.delete(f"/api/documents/{created['id']}").status_code == 204
    assert test_client.get("/api/documents").json() == []
    assert test_client.delete(f"/api/documents/{created['id']}").status_code == 404


# ---------------------------------------------------------------- RAG in the chat


def test_chat_uses_documents_and_saves_sources(
    test_client: TestClient, fake_ollama: FakeOllama
) -> None:
    upload(test_client, "note.txt", TEXT.encode())
    conversation = test_client.post("/api/conversations", json={}).json()

    with test_client.stream(
        "POST",
        "/api/chat",
        json={
            "conversation_id": conversation["id"],
            "messages": [{"role": "user", "content": "What is FastAPI?"}],
            "use_documents": True,
        },
    ) as response:
        list(response.iter_lines())

    detail = test_client.get(f"/api/conversations/{conversation['id']}").json()
    answer = detail["messages"][-1]

    assert answer["sources"], "expected sources with the answer"
    assert answer["sources"][0]["document"] == "note.txt"
    assert "FastAPI" in answer["sources"][0]["snippet"]
    # The document text must be in the prompt sent to the provider.
    assert fake_ollama.last_payload is not None
    assert "note.txt" in json.dumps(fake_ollama.last_payload)


def test_chat_without_documents_works(test_client: TestClient) -> None:
    with test_client.stream(
        "POST",
        "/api/chat",
        json={
            "messages": [{"role": "user", "content": "Hi"}],
            "use_documents": True,
        },
    ) as response:
        assert response.status_code == 200
        list(response.iter_lines())


def test_chat_reports_embedding_error(test_client: TestClient, fake_ollama: FakeOllama) -> None:
    upload(test_client, "x.txt", TEXT.encode())
    fake_ollama.embed_status = 500

    response = test_client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "Hi"}], "use_documents": True},
    )

    assert response.status_code == 503


# ---------------------------------------------------------------- storage


def test_documents_in_repository(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            document = await repository.add_document(
                session, "test.txt", 10, [("first", [1.0, 0.0]), ("second", [0.0, 1.0])]
            )

            assert len(document.chunks) == 2
            chunks = await repository.all_chunks(session)
            assert {chunk.document.name for chunk in chunks} == {"test.txt"}

            assert await repository.delete_document(session, "does-not-exist") is False
            assert await repository.delete_document(session, document.id) is True
            assert await repository.list_documents(session) == []

    asyncio.run(scenario())


def test_sources_validator_with_broken_json(test_client: TestClient, db_factory) -> None:
    """Invalid sources JSON in the database must not crash the API."""

    async def create() -> str:
        async with db_factory() as session:
            conversation = await repository.create_conversation(session)
            await repository.add_message(session, conversation.id, "user", "Hi")
            await repository.add_message(
                session, conversation.id, "assistant", "Hello", sources="not json"
            )
            return conversation.id

    conversation_id = asyncio.run(create())
    detail = test_client.get(f"/api/conversations/{conversation_id}").json()

    assert detail["messages"][-1]["sources"] == []


def test_message_out_handles_sources_in_all_forms() -> None:
    from app.schemas import MessageOut

    base = {"id": "1", "role": "assistant", "content": "x", "created_at": "2026-12-04T00:00:00Z"}
    source = {"document": "a.txt", "position": 0, "snippet": "excerpt"}

    assert MessageOut(**base, sources=None).sources == []
    assert MessageOut(**base, sources="broken").sources == []
    assert MessageOut(**base, sources=json.dumps([source])).sources[0].document == "a.txt"
    assert MessageOut(**base, sources=[source]).sources[0].document == "a.txt"


def test_text_without_boundaries_is_cut_hard() -> None:
    chunks = split_into_chunks("x" * 500, size=200, overlap=10)

    assert len(chunks) >= 3
    assert all(set(chunk) == {"x"} for chunk in chunks)


def test_whitespace_is_skipped() -> None:
    text = "a" * 200 + " " * 300 + "b" * 200
    chunks = split_into_chunks(text, size=200, overlap=0)

    # The part that consists only of spaces is skipped.
    assert chunks[0] == "a" * 200
    assert len(chunks) == 3
    assert all(chunk and chunk == chunk.strip() for chunk in chunks)


def test_embed_in_multiple_batches(fake_ollama: FakeOllama) -> None:
    texts = [f"text {number}" for number in range(70)]

    vectors = asyncio.run(embed(texts))

    assert len(vectors) == 70
