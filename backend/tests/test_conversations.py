"""API-tests voor gesprekken en het bewaren van chatberichten."""

from __future__ import annotations

from fastapi.testclient import TestClient

from conftest import FINAL_TEXT, MODEL


def create_conversation_endpoint(client: TestClient, **payload: object) -> dict:
    response = client.post("/api/conversations", json=payload)
    assert response.status_code == 201
    return response.json()


def test_gesprek_aanmaken(test_client: TestClient) -> None:
    data = create_conversation_endpoint(test_client, title="Mijn gesprek")

    assert data["title"] == "Mijn gesprek"
    assert data["pinned"] is False
    assert data["model"] is None
    assert data["id"]


def test_gesprek_aanmaken_zonder_titel(test_client: TestClient) -> None:
    assert create_conversation_endpoint(test_client)["title"] == "Nieuw gesprek"


def test_lijst_en_detail(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client, title="Eerste")

    lijst = test_client.get("/api/conversations").json()
    detail = test_client.get(f"/api/conversations/{gemaakt['id']}")

    assert [conversation["id"] for conversation in lijst] == [gemaakt["id"]]
    assert detail.status_code == 200
    assert detail.json()["messages"] == []


def test_lijst_zoekt_met_q(test_client: TestClient) -> None:
    create_conversation_endpoint(test_client, title="Koffie")
    create_conversation_endpoint(test_client, title="Thee")

    resultaat = test_client.get("/api/conversations", params={"q": "koffie"}).json()

    assert [conversation["title"] for conversation in resultaat] == ["Koffie"]


def test_wijzigen_van_titel_en_pin(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client)

    response = test_client.patch(
        f"/api/conversations/{gemaakt['id']}",
        json={"title": "Nieuw", "pinned": True},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Nieuw"
    assert response.json()["pinned"] is True


def test_wijzigen_zonder_velden_geeft_400(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client)

    response = test_client.patch(f"/api/conversations/{gemaakt['id']}", json={})

    assert response.status_code == 400


def test_onbekend_gesprek_geeft_404(test_client: TestClient) -> None:
    assert test_client.get("/api/conversations/onbekend").status_code == 404
    assert test_client.patch("/api/conversations/onbekend", json={"title": "x"}).status_code == 404
    assert test_client.delete("/api/conversations/onbekend").status_code == 404
    assert test_client.get("/api/conversations/onbekend/export").status_code == 404


def test_verwijderen(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client)

    assert test_client.delete(f"/api/conversations/{gemaakt['id']}").status_code == 204
    assert test_client.get(f"/api/conversations/{gemaakt['id']}").status_code == 404


def test_export_als_markdown(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client, title="Export")

    response = test_client.get(f"/api/conversations/{gemaakt['id']}/export")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    assert "attachment" in response.headers["content-disposition"]
    assert response.text.startswith("# Export")


def test_export_als_json(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client, title="Export")

    response = test_client.get(
        f"/api/conversations/{gemaakt['id']}/export", params={"formaat": "json"}
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["title"] == "Export"


def test_chat_slaat_berichten_op(test_client: TestClient) -> None:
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


def test_tweede_beurt_laat_de_titel_staan(test_client: TestClient) -> None:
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


def test_chat_zonder_gesprek_slaat_niets_op(test_client: TestClient) -> None:
    with test_client.stream(
        "POST",
        "/api/chat",
        json={"messages": [{"role": "user", "content": "Hoi"}]},
    ) as response:
        list(response.iter_lines())

    assert test_client.get("/api/conversations").json() == []


def test_chat_met_onbekend_gesprek_geeft_404(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/chat",
        json={
            "conversation_id": "onbekend",
            "messages": [{"role": "user", "content": "Hoi"}],
        },
    )

    assert response.status_code == 404


def test_model_per_gesprek_wijzigen(test_client: TestClient) -> None:
    gemaakt = create_conversation_endpoint(test_client)

    response = test_client.patch(
        f"/api/conversations/{gemaakt['id']}", json={"model": "qwen2.5:7b"}
    )

    assert response.status_code == 200
    assert response.json()["model"] == "qwen2.5:7b"


def test_regenerate_vervangt_het_antwoord(test_client: TestClient) -> None:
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
