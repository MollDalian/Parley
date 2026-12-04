"""API-tests: health, modellen, streaming chat en invoervalidatie."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.config import settings as real_settings
from app.main import _sse, app, model_beschikbaar
from conftest import FINAL_TEXT, MODEL, FakeOllama, use_settings

USER = {"role": "user", "content": "Hoi"}


def read_events(response) -> list[tuple[str, dict]]:
    """Leest SSE-frames uit een TestClient-respons."""
    events: list[tuple[str, dict]] = []
    event = "message"
    data: list[str] = []

    for line in response.iter_lines():
        if line == "":
            if data:
                events.append((event, json.loads("\n".join(data))))
            event, data = "message", []
            continue
        if line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            data.append(line[5:].strip())

    return events


# ---------------------------------------------------------------- health


def test_health_meldt_bereikbare_ollama(test_client: TestClient) -> None:
    response = test_client.get("/api/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "ok"
    assert data["ollama_reachable"] is True
    assert data["model_available"] is True
    assert MODEL in data["models"]
    assert data["max_input_chars"] == real_settings.max_input_chars
    assert data["max_messages"] == real_settings.max_messages


def test_health_gedegradeerd_zonder_ollama(monkeypatch) -> None:
    use_settings(monkeypatch, ollama_base_url="http://127.0.0.1:9")
    with TestClient(app) as client:
        data = client.get("/api/health").json()

    assert data["status"] == "degraded"
    assert data["ollama_reachable"] is False
    assert data["model_available"] is False
    assert "niet bereikbaar" in data["detail"]


def test_health_meldt_ontbrekend_model(fake_ollama: FakeOllama, monkeypatch) -> None:
    use_settings(
        monkeypatch,
        ollama_base_url=fake_ollama.base_url,
        ollama_model="bestaat-niet",
    )
    with TestClient(app) as client:
        data = client.get("/api/health").json()

    assert data["ollama_reachable"] is True
    assert data["model_available"] is False
    assert "ollama pull bestaat-niet" in data["detail"]


def test_health_herkent_model_met_latest_tag(fake_ollama: FakeOllama, monkeypatch) -> None:
    """Ollama noemt het standaardmodel 'llama3.2:latest'; dat mag niet als ontbrekend gelden."""
    fake_ollama.models = ["llama3.2:latest"]
    use_settings(
        monkeypatch,
        ollama_base_url=fake_ollama.base_url,
        ollama_model="llama3.2",
    )
    with TestClient(app) as client:
        data = client.get("/api/health").json()

    assert data["model_available"] is True
    assert "detail" not in data


@pytest.mark.parametrize(
    ("geconfigureerd", "modellen", "verwacht"),
    [
        ("llama3.2", ["llama3.2"], True),
        ("llama3.2", ["llama3.2:latest"], True),
        ("llama3.2", ["llama3.2:3b"], True),
        ("llama3.2:latest", ["llama3.2"], True),
        ("llama3.2", ["qwen2.5:7b"], False),
        ("llama3.2", [], False),
    ],
)
def test_model_beschikbaar(geconfigureerd: str, modellen: list[str], verwacht: bool) -> None:
    assert model_beschikbaar(geconfigureerd, modellen) is verwacht


def test_modellen_endpoint(test_client: TestClient) -> None:
    data = test_client.get("/api/models").json()
    assert data["default"] == MODEL
    assert MODEL in data["models"]


def test_modellen_endpoint_503_zonder_ollama(monkeypatch) -> None:
    use_settings(monkeypatch, ollama_base_url="http://127.0.0.1:9")
    with TestClient(app) as client:
        response = client.get("/api/models")

    assert response.status_code == 503


# ---------------------------------------------------------------- chat


def test_chat_streamt_volledig_antwoord(test_client: TestClient) -> None:
    with test_client.stream("POST", "/api/chat", json={"messages": [USER]}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        events = read_events(response)

    kinds = [kind for kind, _ in events]
    assert kinds[0] == "start"
    assert kinds[-1] == "done"
    assert kinds.count("delta") == 3

    text = "".join(payload["text"] for kind, payload in events if kind == "delta")
    assert text == FINAL_TEXT
    assert events[-1][1]["eval_count"] == 12
    assert events[-1][1]["model"] == MODEL


def test_chat_stuurt_systeemprompt_en_opties(
    test_client: TestClient, fake_ollama: FakeOllama
) -> None:
    with test_client.stream("POST", "/api/chat", json={"messages": [USER]}) as response:
        read_events(response)

    payload = fake_ollama.last_payload
    assert payload is not None
    assert payload["stream"] is True
    assert payload["model"] == MODEL
    assert payload["messages"][0] == {
        "role": "system",
        "content": real_settings.system_prompt,
    }
    assert payload["messages"][1] == USER
    assert payload["options"]["num_predict"] == real_settings.max_tokens


def test_chat_onbekend_model_geeft_error_event(test_client: TestClient) -> None:
    with test_client.stream(
        "POST",
        "/api/chat",
        json={"model": "missing-model", "messages": [USER]},
    ) as response:
        events = read_events(response)

    errors = [payload for kind, payload in events if kind == "error"]
    assert len(errors) == 1
    assert "ollama pull missing-model" in errors[0]["message"]


def test_chat_weigert_laatste_bericht_van_assistent(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/chat",
        json={"messages": [{"role": "assistant", "content": "Hallo"}]},
    )
    assert response.status_code == 400
    assert "gebruiker" in response.json()["detail"]


def test_chat_weigert_te_lange_invoer(test_client: TestClient) -> None:
    bericht = "x" * (real_settings.max_input_chars + 10)
    response = test_client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": bericht}]},
    )
    assert response.status_code == 413
    assert "te lang" in response.json()["detail"].lower()


def test_chat_weigert_te_veel_berichten(test_client: TestClient) -> None:
    berichten = [
        {"role": "user" if index % 2 == 0 else "assistant", "content": "x"}
        for index in range(real_settings.max_messages + 1)
    ]
    berichten[-1] = {"role": "user", "content": "x"}

    response = test_client.post("/api/chat", json={"messages": berichten})
    assert response.status_code == 413


def test_chat_weigert_lege_berichtenlijst(test_client: TestClient) -> None:
    assert test_client.post("/api/chat", json={"messages": []}).status_code == 422


def test_chat_weigert_te_lange_temperatuur(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/chat",
        json={"messages": [USER], "temperature": 5},
    )
    assert response.status_code == 422


# ---------------------------------------------------------------- SSE-frames


def test_sse_frame_escapet_newlines() -> None:
    frame = _sse("delta", {"text": "regel 1\nregel 2"})
    assert frame.endswith("\n\n")
    assert "\n\n" not in frame[:-2]
    payload = json.loads(frame.split("data:", 1)[1].strip())
    assert payload["text"] == "regel 1\nregel 2"
