"""API tests: health, models, streaming chat and input validation."""

from __future__ import annotations

import asyncio
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import repository
from app.config import settings as real_settings
from app.main import _event_stream, _sse, app, model_available, mount_frontend
from app.providers import ProviderError
from conftest import FINAL_TEXT, MODEL, FakeOllama, use_settings

USER = {"role": "user", "content": "Hi"}


def read_events(response) -> list[tuple[str, dict]]:
    """Read SSE frames from a TestClient response."""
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


def test_health_reports_reachable_ollama(test_client: TestClient) -> None:
    response = test_client.get("/api/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "ok"
    assert data["ollama_reachable"] is True
    assert data["model_available"] is True
    assert MODEL in data["models"]
    assert data["max_input_chars"] == real_settings.max_input_chars
    assert data["max_messages"] == real_settings.max_messages


def test_health_degraded_without_ollama(monkeypatch, db_factory) -> None:
    use_settings(monkeypatch, ollama_base_url="http://127.0.0.1:9")
    with TestClient(app) as client:
        data = client.get("/api/health").json()

    assert data["status"] == "degraded"
    assert data["ollama_reachable"] is False
    assert data["model_available"] is False
    assert "not reachable" in data["detail"]


def test_health_reports_missing_model(fake_ollama: FakeOllama, monkeypatch, db_factory) -> None:
    use_settings(
        monkeypatch,
        ollama_base_url=fake_ollama.base_url,
        ollama_model="does-not-exist",
    )
    with TestClient(app) as client:
        data = client.get("/api/health").json()

    assert data["ollama_reachable"] is True
    assert data["model_available"] is False
    assert "does-not-exist" in data["detail"]


def test_health_recognises_model_with_latest_tag(
    fake_ollama: FakeOllama, monkeypatch, db_factory
) -> None:
    """Ollama calls the default model 'llama3.2:latest'; that must not count as missing."""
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
    ("configured", "models", "expected"),
    [
        ("llama3.2", ["llama3.2"], True),
        ("llama3.2", ["llama3.2:latest"], True),
        ("llama3.2", ["llama3.2:3b"], True),
        ("llama3.2:latest", ["llama3.2"], True),
        ("llama3.2", ["qwen2.5:7b"], False),
        ("llama3.2", [], False),
    ],
)
def test_model_available(configured: str, models: list[str], expected: bool) -> None:
    assert model_available(configured, models) is expected


def test_models_endpoint(test_client: TestClient) -> None:
    data = test_client.get("/api/models").json()
    assert data["default"] == MODEL
    assert MODEL in data["models"]


def test_models_endpoint_leaves_out_embedding_models(
    test_client: TestClient, fake_ollama: FakeOllama
) -> None:
    fake_ollama.embedding_models = ["nomic-embed-text:latest"]

    data = test_client.get("/api/models").json()

    assert data["models"] == sorted(fake_ollama.models)


def test_models_endpoint_503_without_ollama(monkeypatch, db_factory) -> None:
    use_settings(monkeypatch, ollama_base_url="http://127.0.0.1:9")
    with TestClient(app) as client:
        response = client.get("/api/models")

    assert response.status_code == 503


# ---------------------------------------------------------------- chat


def test_chat_streams_full_answer(test_client: TestClient) -> None:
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


def test_chat_sends_system_prompt_and_options(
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


def test_chat_unknown_model_yields_error_event(test_client: TestClient) -> None:
    with test_client.stream(
        "POST",
        "/api/chat",
        json={"model": "missing-model", "messages": [USER]},
    ) as response:
        events = read_events(response)

    errors = [payload for kind, payload in events if kind == "error"]
    assert len(errors) == 1
    assert "ollama pull missing-model" in errors[0]["message"]


def test_chat_rejects_last_assistant_message(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/chat",
        json={"messages": [{"role": "assistant", "content": "Hello"}]},
    )
    assert response.status_code == 400
    assert "user" in response.json()["detail"]


def test_chat_rejects_too_long_input(test_client: TestClient) -> None:
    message = "x" * (real_settings.max_input_chars + 10)
    response = test_client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": message}]},
    )
    assert response.status_code == 413
    assert "too long" in response.json()["detail"].lower()


def test_chat_rejects_too_many_messages(test_client: TestClient) -> None:
    messages = [
        {"role": "user" if index % 2 == 0 else "assistant", "content": "x"}
        for index in range(real_settings.max_messages + 1)
    ]
    messages[-1] = {"role": "user", "content": "x"}

    response = test_client.post("/api/chat", json={"messages": messages})
    assert response.status_code == 413


def test_chat_rejects_empty_message_list(test_client: TestClient) -> None:
    assert test_client.post("/api/chat", json={"messages": []}).status_code == 422


def test_chat_rejects_out_of_range_temperature(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/chat",
        json={"messages": [USER], "temperature": 5},
    )
    assert response.status_code == 422


# ---------------------------------------------------------------- SSE frames


def test_sse_frame_escapes_newlines() -> None:
    frame = _sse("delta", {"text": "line 1\nline 2"})
    assert frame.endswith("\n\n")
    assert "\n\n" not in frame[:-2]
    payload = json.loads(frame.split("data:", 1)[1].strip())
    assert payload["text"] == "line 1\nline 2"


# ---------------------------------------------------------------- SSE generator


class FakeProvider:
    """Provider that returns fixed chunks, without HTTP."""

    name = "test"
    label = "Test"
    default_model = MODEL
    max_tokens = None

    def __init__(self, *chunks: dict, error: BaseException | None = None) -> None:
        self._chunks = chunks
        self._error = error

    async def list_models(self) -> list[str]:
        return [MODEL]

    async def stream(self, model, messages, *, temperature, max_tokens, timeout):
        for chunk in self._chunks:
            yield chunk
        if self._error is not None:
            raise self._error


async def _collect(gen) -> list[str]:
    return [frame async for frame in gen]


def parse_frames(frames: list[str]) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for frame in frames:
        event = "message"
        data: list[str] = []
        for line in frame.split("\n"):
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].strip())
        if data:
            events.append((event, json.loads("\n".join(data))))
    return events


def run_generator(provider) -> list[tuple[str, dict]]:
    return parse_frames(asyncio.run(_collect(_event_stream(provider, MODEL, [USER], 0.7))))


def test_event_stream_finishes_without_done_chunk() -> None:
    events = run_generator(FakeProvider({"text": "Hi"}))

    assert [kind for kind, _ in events] == ["start", "delta", "done"]
    assert events[-1][1]["chars"] == 2


def test_event_stream_catches_unexpected_error() -> None:
    events = run_generator(FakeProvider(error=RuntimeError("boom")))

    assert [kind for kind, _ in events] == ["start", "error"]
    assert "boom" in events[-1][1]["message"]


def test_event_stream_translates_provider_error() -> None:
    events = run_generator(FakeProvider(error=ProviderError("provider broken")))

    assert events[-1][0] == "error"
    assert "provider broken" in events[-1][1]["message"]


def test_event_stream_propagates_cancellation() -> None:
    with pytest.raises(asyncio.CancelledError):
        run_generator(FakeProvider(error=asyncio.CancelledError()))


# ---------------------------------------------------------------- saving answers


def test_event_stream_saves_stopped_answer(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            conversation = await repository.create_conversation(session)
            provider = FakeProvider({"text": "Half"}, error=asyncio.CancelledError())

            with pytest.raises(asyncio.CancelledError):
                await _collect(
                    _event_stream(
                        provider,
                        MODEL,
                        [USER],
                        0.7,
                        session=session,
                        conversation_id=conversation.id,
                    )
                )

            messages = await repository.list_messages(session, conversation.id)

            assert [message.content for message in messages] == ["Half"]
            assert messages[0].stopped is True

    asyncio.run(scenario())


def test_event_stream_without_conversation_saves_nothing(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            frames = await _collect(
                _event_stream(
                    FakeProvider({"text": "Hi"}, {"done": True}),
                    MODEL,
                    [USER],
                    0.7,
                    session=session,
                )
            )

            assert "event: done" in frames[-1]

    asyncio.run(scenario())


def test_event_stream_saves_no_empty_answer(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            conversation = await repository.create_conversation(session)

            frames = await _collect(
                _event_stream(
                    FakeProvider(),
                    MODEL,
                    [USER],
                    0.7,
                    session=session,
                    conversation_id=conversation.id,
                )
            )

            assert "event: done" in frames[-1]
            assert await repository.list_messages(session, conversation.id) == []

    asyncio.run(scenario())


def test_event_stream_survives_storage_error(monkeypatch, db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            conversation = await repository.create_conversation(session)

            async def broken_add_message(*args: object, **kwargs: object) -> None:
                raise RuntimeError("database broken")

            monkeypatch.setattr("app.repository.add_message", broken_add_message)

            frames = await _collect(
                _event_stream(
                    FakeProvider({"text": "Hi"}, {"done": True}),
                    MODEL,
                    [USER],
                    0.7,
                    session=session,
                    conversation_id=conversation.id,
                )
            )

            assert "event: done" in frames[-1]

    asyncio.run(scenario())


# ---------------------------------------------------------------- providers and static frontend


def test_chat_with_unknown_provider_returns_400(test_client: TestClient) -> None:
    response = test_client.post(
        "/api/chat",
        json={
            "provider": "does-not-exist",
            "messages": [{"role": "user", "content": "Hi"}],
        },
    )

    assert response.status_code == 400
    assert "does-not-exist" in response.json()["detail"]


def test_root_without_build_points_to_api(test_client: TestClient, monkeypatch, work_dir) -> None:
    # Independent of whether a local frontend build exists.
    use_settings(monkeypatch, frontend_dist=work_dir / "no-build")

    response = test_client.get("/")

    assert response.status_code == 200
    data = response.json()
    assert data["docs"] == "/docs"
    assert "npm run dev" in data["frontend"]


def test_root_serves_built_frontend(test_client: TestClient, monkeypatch, work_dir) -> None:
    dist = work_dir / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<h1>hi</h1>", encoding="utf-8")
    use_settings(monkeypatch, frontend_dist=dist)

    response = test_client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "hi" in response.text


def test_mount_frontend_only_when_directory_exists(work_dir) -> None:
    other_app = FastAPI()
    dist = work_dir / "dist"

    assert mount_frontend(other_app, dist) is False

    dist.mkdir()
    (dist / "index.html").write_text("<html></html>", encoding="utf-8")

    assert mount_frontend(other_app, dist) is True
