"""API-tests voor gesprekken en het bewaren van chatberichten."""

from __future__ import annotations

from fastapi.testclient import TestClient

from conftest import FINAL_TEXT, MODEL


def create_conversation_endpoint(client: TestClient, **payload: object) -> dict:
    response = client.post("/api/conversations", json=payload)
    assert response.status_code == 201
    return response.json()


def test_create_conversation(test_client: TestClient) -> None:
    data = create_conversation_endpoint(test_client, title="Mijn gesprek")

    assert data["title"] == "Mijn gesprek"
    assert data["pinned"] is False
    assert data["model"] is None
    assert data["id"]


def test_create_conversation_without_title(test_client: TestClient) -> None:
    assert create_conversation_endpoint(test_client)["title"] == "Nieuw gesprek"


def test_list_and_detail(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client, title="Eerste")

    lijst = test_client.get("/api/conversations").json()
    detail = test_client.get(f"/api/conversations/{gemaakt['id']}")

    assert [conversation["id"] for conversation in lijst] == [gemaakt["id"]]
    assert detail.status_code == 200
    assert detail.json()["messages"] == []


def test_list_searches_with_q(test_client: TestClient) -> None:
    create_conversation_endpoint(test_client, title="Koffie")
    create_conversation_endpoint(test_client, title="Thee")

    resultaat = test_client.get("/api/conversations", params={"q": "koffie"}).json()

    assert [conversation["title"] for conversation in resultaat] == ["Koffie"]


def test_update_title_and_pin(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client)

    response = test_client.patch(
        f"/api/conversations/{gemaakt['id']}",
        json={"title": "Nieuw", "pinned": True},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Nieuw"
    assert response.json()["pinned"] is True


def test_update_without_fields_returns_400(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client)

    response = test_client.patch(f"/api/conversations/{gemaakt['id']}", json={})

    assert response.status_code == 400


def test_unknown_conversation_returns_404(test_client: TestClient) -> None:
    assert test_client.get("/api/conversations/onbekend").status_code == 404
    assert test_client.patch("/api/conversations/onbekend", json={"title": "x"}).status_code == 404
    assert test_client.delete("/api/conversations/onbekend").status_code == 404
    assert test_client.get("/api/conversations/onbekend/export").status_code == 404


def test_delete_conversation(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client)

    assert test_client.delete(f"/api/conversations/{gemaakt['id']}").status_code == 204
    assert test_client.get(f"/api/conversations/{gemaakt['id']}").status_code == 404


def test_export_as_markdown(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client, title="Export")

    response = test_client.get(f"/api/conversations/{gemaakt['id']}/export")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert "attachment" in response.headers["content-disposition"]
    assert response.text.startswith("# Export")


def test_export_as_json(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client, title="Export")

    response = test_client.get(
        f"/api/conversations/{gemaakt['id']}/export", params={"formaat": "json"}
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["title"] == "Export"


def test_chat_saves_messages(test_client: TestClient) -> None:
    conversation = create_conversation_endpoint(test_client)

    with test_client.stream(
        "POST",
        "/api/chat",
        json={
            "conversation_id": conversation["id"],
            "messages": [{"role": "user", "content": "Wat is FastAPI?"}],
        },
    ) as response:
        assert response.status_code == 200
        list(response.iter_lines())

    detail = test_client.get(f"/api/conversations/{conversation['id']}").json()

    assert [message["role"] for message in detail["messages"]] == ["user", "assistant"]
    assert detail["messages"][1]["content"] == FINAL_TEXT
    assert detail["title"] == "Wat is FastAPI?"
    assert detail["model"] == MODEL


def test_second_turn_keeps_title(test_client: TestClient) -> None:
    conversation = create_conversation_endpoint(test_client)

    for text in ("Eerste vraag", "Tweede vraag"):
        with test_client.stream(
            "POST",
            "/api/chat",
            json={
                "conversation_id": conversation["id"],
                "messages": [{"role": "user", "content": text}],
            },
        ) as response:
            list(response.iter_lines())

    detail = test_client.get(f"/api/conversations/{conversation['id']}").json()

    assert detail["title"] == "Eerste vraag"
    assert len(detail["messages"]) == 4


def test_chat_without_conversation_saves_nothing(test_client: TestClient) -> None:
    with test_client.stream(
        "POST",
        "/api/chat",
        json={"messages": [{"role": "user", "content": "Hoi"}]},
    ) as response:
        list(response.iter_lines())

    assert test_client.get("/api/conversations").json() == []


def test_chat_with_unknown_conversation_returns_404(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/chat",
        json={
            "conversation_id": "onbekend",
            "messages": [{"role": "user", "content": "Hoi"}],
        },
    )

    assert response.status_code == 404


def test_update_model_per_conversation(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client)

    response = test_client.patch(
        f"/api/conversations/{gemaakt['id']}", json={"model": "qwen2.5:7b"}
    )

    assert response.status_code == 200
    assert response.json()["model"] == "qwen2.5:7b"


def test_regenerate_replaces_answer(test_client: TestClient) -> None:
    conversation = create_conversation_endpoint(test_client)
    question = {"role": "user", "content": "Wat is FastAPI?"}

    with test_client.stream(
        "POST",
        "/api/chat",
        json={"conversation_id": conversation["id"], "messages": [question]},
    ) as response:
        list(response.iter_lines())

    with test_client.stream(
        "POST",
        "/api/chat",
        json={
            "conversation_id": conversation["id"],
            "messages": [question],
            "regenerate": True,
        },
    ) as response:
        list(response.iter_lines())

    detail = test_client.get(f"/api/conversations/{conversation['id']}").json()
    berichten = detail["messages"]

    assert [message["role"] for message in berichten] == ["user", "assistant"]
    assert berichten[1]["model"] == MODEL
    assert berichten[1]["provider"] == "ollama"
