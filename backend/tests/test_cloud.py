"""Tests for the cloud providers that run on the user's own API key."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import logging
import threading
import time
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlsplit

import pytest

from app import cloud, ratelimit
from app.cloud import CLOUD_SPECS, cloud_provider, usable_models
from app.providers import OpenAIProvider, ProviderError
from conftest import use_settings

KEY = "sk-test-0123456789"


class FakeCloud:
    """One fake server that speaks both the Anthropic and the OpenAI dialect."""

    def __init__(self) -> None:
        self.status = 200
        self.body: Any = None
        self.models: Any = {"data": [{"id": "claude-b"}, {"id": "claude-a"}]}
        self.lines: list[str] = []
        self.delay = 0.0
        self.requests: list[tuple[str, dict[str, str], dict | None]] = []
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Handler, fake=self))
        threading.Thread(target=self._httpd.serve_forever, daemon=True).start()

    @property
    def base_url(self) -> str:
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}"

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def __init__(self, *args, fake: FakeCloud, **kwargs) -> None:
        self.fake = fake
        super().__init__(*args, **kwargs)

    def log_message(self, *args) -> None:
        pass

    def _record(self, payload: dict | None) -> None:
        headers = {name.lower(): value for name, value in self.headers.items()}
        self.fake.requests.append((urlsplit(self.path).path, headers, payload))

    def _reply(self, status: int, body: bytes) -> None:
        self.send_response(status)
        self.end_headers()
        self.wfile.write(body)

    def _error(self) -> None:
        body = self.fake.body
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self._reply(self.fake.status, raw)

    def do_GET(self) -> None:
        self._record(None)
        if self.fake.status != 200:
            self._error()
            return
        models = self.fake.models
        raw = models if isinstance(models, bytes) else json.dumps(models).encode()
        self._reply(200, raw)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        self._record(json.loads(self.rfile.read(length)))
        if self.fake.status != 200:
            self._error()
            return
        self.send_response(200)
        self.end_headers()
        time.sleep(self.fake.delay)
        for line in self.fake.lines:
            self.wfile.write(f"{line}\n\n".encode())


@pytest.fixture()
def cloud_server(monkeypatch):
    """Points every vendor at the fake server."""
    server = FakeCloud()
    for name, spec in list(CLOUD_SPECS.items()):
        monkeypatch.setitem(CLOUD_SPECS, name, dataclasses.replace(spec, base_url=server.base_url))
    yield server
    server.stop()


def _data(payload: dict) -> str:
    return f"data: {json.dumps(payload)}"


CLAUDE_ANSWER = [
    "event: message_start",
    _data({"type": "message_start"}),
    _data({"type": "content_block_delta", "delta": {"type": "thinking_delta", "thinking": "x"}}),
    _data({"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Hello"}}),
    "data: not json",
    _data({"type": "message_delta", "delta": {"stop_reason": "end_turn"}}),
    _data({"type": "message_stop"}),
]


def _stream(name: str, model: str, *, timeout: float = 5.0) -> list[dict]:
    async def run() -> list[dict]:
        provider = cloud_provider(name, KEY)
        return [
            chunk
            async for chunk in provider.stream(
                model,
                [
                    {"role": "system", "content": "Be brief."},
                    {"role": "user", "content": "Hi"},
                ],
                temperature=0.7,
                max_tokens=100,
                timeout=timeout,
            )
        ]

    return asyncio.run(run())


# ---------------------------------------------------------------- model lists


@pytest.mark.parametrize(
    ("name", "ids", "expected"),
    [
        (
            "openai-cloud",
            ["gpt-5", "o3-mini", "text-embedding-3-small", "whisper-1", "gpt-4o-audio-preview"],
            ["gpt-5", "o3-mini"],
        ),
        (
            "google",
            ["models/gemini-2.5-flash", "models/gemini-embedding-001", "models/imagen-4"],
            ["gemini-2.5-flash"],
        ),
        ("mistral", ["mistral-small-latest", "mistral-embed"], ["mistral-small-latest"]),
        ("groq", ["llama-3.3-70b-versatile", "whisper-large-v3"], ["llama-3.3-70b-versatile"]),
        ("openrouter", ["openai/gpt-5"], ["openai/gpt-5"]),
    ],
)
def test_only_chat_models_remain(name: str, ids: list[str], expected: list[str]) -> None:
    assert usable_models(CLOUD_SPECS[name], ids) == expected


def test_anthropic_models_keep_the_api_order(cloud_server: FakeCloud) -> None:
    models = asyncio.run(cloud_provider("anthropic", KEY).list_models())

    path, headers, _ = cloud_server.requests[0]
    assert models == ["claude-b", "claude-a"]
    assert path == "/models"
    assert headers["x-api-key"] == KEY
    assert headers["anthropic-version"] == cloud.ANTHROPIC_VERSION
    assert "authorization" not in headers


@pytest.mark.parametrize("name", ["anthropic", "mistral"])
@pytest.mark.parametrize("answer", [b"not json", [1, 2]])
def test_unexpected_model_list(cloud_server: FakeCloud, name: str, answer: Any) -> None:
    cloud_server.models = answer

    with pytest.raises(ProviderError, match="unexpected"):
        asyncio.run(cloud_provider(name, KEY).list_models())


@pytest.mark.parametrize("name", ["anthropic", "mistral"])
def test_unreachable_vendor(monkeypatch, name: str) -> None:
    spec = dataclasses.replace(CLOUD_SPECS[name], base_url="http://127.0.0.1:9")
    monkeypatch.setitem(CLOUD_SPECS, name, spec)

    with pytest.raises(ProviderError, match="not reachable"):
        asyncio.run(cloud_provider(name, KEY).list_models())


def test_public_model_list_still_checks_the_key(cloud_server: FakeCloud) -> None:
    asyncio.run(cloud_provider("openrouter", KEY).list_models())

    assert [path for path, _, _ in cloud_server.requests] == ["/key", "/models"]


# ---------------------------------------------------------------- error messages


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (401, {}, "rejected"),
        (402, {}, "credit"),
        (400, {"error": {"message": f"bad request with {KEY}"}}, "bad request with ***"),
        (400, [{"error": {"message": "list form"}}], "list form"),
        (400, {"error": "text only"}, "text only"),
        (500, {"error": {"code": 1}}, "status 500."),
        (500, b"<html>", "status 500."),
        (500, [], "status 500."),
        (500, "loose", "status 500."),
        (500, 7, "status 500."),
    ],
)
def test_errors_are_readable_and_hide_the_key(
    cloud_server: FakeCloud, status: int, body: Any, expected: str
) -> None:
    cloud_server.status = status
    cloud_server.body = body

    with pytest.raises(ProviderError) as info:
        asyncio.run(cloud_provider("anthropic", KEY).list_models())

    assert expected in str(info.value)
    assert KEY not in str(info.value)


# ---------------------------------------------------------------- Anthropic stream


def test_anthropic_stream_gives_text_only(cloud_server: FakeCloud) -> None:
    cloud_server.lines = CLAUDE_ANSWER

    chunks = _stream("anthropic", "claude-haiku-4-5")

    assert chunks == [{"text": "Hello"}, {"done": True}]
    path, headers, payload = cloud_server.requests[0]
    assert path == "/messages"
    assert payload == {
        "model": "claude-haiku-4-5",
        "max_tokens": 100,
        "stream": True,
        "system": "Be brief.",
        "messages": [{"role": "user", "content": "Hi"}],
    }
    assert "anthropic-beta" not in headers


def test_anthropic_fallback_for_models_that_can_decline(cloud_server: FakeCloud) -> None:
    cloud_server.lines = CLAUDE_ANSWER

    _stream("anthropic", "claude-opus-5-5")

    _, headers, payload = cloud_server.requests[0]
    assert payload is not None and payload["fallbacks"] == "default"
    assert headers["anthropic-beta"] == cloud.FALLBACK_BETA


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        ({"type": "message_delta", "delta": {"stop_reason": "refusal"}}, "declined"),
        ({"type": "error", "error": {"type": "overloaded_error"}}, "broke off"),
    ],
)
def test_anthropic_stream_failures(cloud_server: FakeCloud, event: dict, expected: str) -> None:
    cloud_server.lines = [_data(event)]

    with pytest.raises(ProviderError, match=expected):
        _stream("anthropic", "claude-opus-5-5")


def test_anthropic_stream_that_just_ends(cloud_server: FakeCloud) -> None:
    cloud_server.lines = []

    assert _stream("anthropic", "claude-opus-5-5") == []


def test_anthropic_stream_status_error(cloud_server: FakeCloud) -> None:
    cloud_server.status = 401
    cloud_server.body = {}

    with pytest.raises(ProviderError, match="rejected"):
        _stream("anthropic", "claude-opus-5-5")


def test_anthropic_stream_timeout(cloud_server: FakeCloud) -> None:
    cloud_server.delay = 0.6

    with pytest.raises(ProviderError, match="in time"):
        _stream("anthropic", "claude-opus-5-5", timeout=0.2)


def test_anthropic_stream_connection_error(monkeypatch) -> None:
    spec = dataclasses.replace(CLOUD_SPECS["anthropic"], base_url="http://127.0.0.1:9")
    monkeypatch.setitem(CLOUD_SPECS, "anthropic", spec)

    with pytest.raises(ProviderError, match="connect"):
        _stream("anthropic", "claude-opus-5-5")


# ---------------------------------------------------------------- OpenAI dialect


def test_openai_uses_its_own_token_field_and_no_temperature(cloud_server: FakeCloud) -> None:
    cloud_server.lines = ["data: [DONE]"]

    _stream("openai-cloud", "gpt-5")

    _, headers, payload = cloud_server.requests[0]
    assert headers["authorization"] == f"Bearer {KEY}"
    assert payload is not None
    assert payload["max_completion_tokens"] == 100
    assert "max_tokens" not in payload
    assert "temperature" not in payload


def test_compatible_vendors_get_temperature(cloud_server: FakeCloud) -> None:
    cloud_server.lines = ["data: [DONE]"]

    _stream("mistral", "mistral-small-latest")

    _, _, payload = cloud_server.requests[0]
    assert payload is not None
    assert payload["max_tokens"] == 100
    assert payload["temperature"] == 0.7


def test_error_halfway_an_openai_stream(cloud_server: FakeCloud) -> None:
    cloud_server.lines = [_data({"error": {"message": "broken"}})]

    with pytest.raises(ProviderError, match="broke off"):
        _stream("openrouter", "openrouter/auto")


# ---------------------------------------------------------------- API


def test_catalogue_lists_vendors_without_addresses(test_client) -> None:
    vendors = test_client.get("/api/providers").json()

    assert [vendor["name"] for vendor in vendors] == list(CLOUD_SPECS)
    assert all(set(vendor) == {"name", "label", "key_url"} for vendor in vendors)


def test_models_for_a_key(test_client, cloud_server: FakeCloud) -> None:
    response = test_client.get("/api/providers/anthropic/models", headers={"X-Provider-Key": KEY})

    assert response.status_code == 200
    assert response.json() == {
        "models": ["claude-b", "claude-a"],
        "default_model": "claude-opus-5-5",
    }
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({}, "Enter your API key"),
        ({"X-Provider-Key": "kort"}, "does not look valid"),
        ({"X-Provider-Key": "with a space inside"}, "does not look valid"),
    ],
)
def test_missing_or_malformed_key(test_client, headers: dict, expected: str) -> None:
    response = test_client.get("/api/providers/anthropic/models", headers=headers)

    assert response.status_code == 400
    assert expected in response.json()["detail"]
    assert "space inside" not in response.text


def test_rejected_key(test_client, cloud_server: FakeCloud) -> None:
    cloud_server.status = 401
    cloud_server.body = {}

    response = test_client.get("/api/providers/mistral/models", headers={"X-Provider-Key": KEY})

    assert response.status_code == 502
    assert "rejected" in response.json()["detail"]


def test_unknown_vendor(test_client) -> None:
    response = test_client.get("/api/providers/unknown/models", headers={"X-Provider-Key": KEY})

    assert response.status_code == 404


def test_checking_keys_is_limited_apart_from_chat(test_client, cloud_server, monkeypatch) -> None:
    use_settings(monkeypatch, rate_limit_per_minute=1, ollama_base_url="http://127.0.0.1:9")
    ratelimit.reset()
    url = "/api/providers/anthropic/models"
    headers = {"X-Provider-Key": KEY}

    assert test_client.get(url, headers=headers).status_code == 200
    assert test_client.get(url, headers=headers).status_code == 429
    cloud_server.lines = CLAUDE_ANSWER
    assert _chat(test_client).status_code == 200


def _chat(client, *, key: str | None = KEY, **extra: Any):
    return client.post(
        "/api/chat",
        json={
            "provider": "anthropic",
            "model": "claude-opus-5-5",
            "messages": [{"role": "user", "content": "Hi"}],
            **extra,
        },
        headers={"X-Provider-Key": key} if key else {},
    )


def test_chat_on_the_users_key(test_client, cloud_server: FakeCloud, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    cloud_server.lines = CLAUDE_ANSWER
    conversation = test_client.post("/api/conversations", json={}).json()["id"]

    response = _chat(test_client, conversation_id=conversation)

    assert "Hello" in response.text
    assert cloud_server.requests[0][1]["x-api-key"] == KEY
    assert cloud_server.requests[0][2]["max_tokens"] == CLOUD_SPECS["anthropic"].max_tokens
    stored = test_client.get(f"/api/conversations/{conversation}").json()
    assert stored["messages"][-1]["provider"] == "anthropic"
    # The key ends up nowhere: not in the answer, the database or the log.
    assert KEY not in response.text
    assert KEY not in json.dumps(stored)
    assert KEY not in caplog.text


def test_chat_without_key_saves_nothing(test_client, cloud_server: FakeCloud) -> None:
    conversation = test_client.post("/api/conversations", json={}).json()["id"]

    response = _chat(test_client, key=None, conversation_id=conversation)

    assert response.status_code == 400
    assert cloud_server.requests == []
    assert test_client.get(f"/api/conversations/{conversation}").json()["messages"] == []


def test_key_is_not_sent_to_the_local_provider(test_client, fake_ollama) -> None:
    response = test_client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "Hi"}]},
        headers={"X-Provider-Key": KEY},
    )

    assert response.status_code == 200
    assert KEY not in json.dumps(fake_ollama.last_payload)


def test_error_detail_without_a_known_key(cloud_server: FakeCloud) -> None:
    cloud_server.status = 400
    cloud_server.body = {"error": {"message": "bad request"}}
    provider = OpenAIProvider(cloud_server.base_url, None, "model")

    with pytest.raises(ProviderError, match="bad request"):
        asyncio.run(provider.list_models())
