"""Tests for the provider layer: Ollama and OpenAI-compatible."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import threading
import time
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from app import providers
from app.config import settings as real_settings
from app.providers import OpenAIProvider, ProviderError, build_providers, provider_status
from conftest import FakeOllama

MODEL = "test-model"


class FakeOpenAI:
    """Small OpenAI-compatible server for the tests."""

    def __init__(self) -> None:
        self.models_status = 200
        self.chat_status = 200
        self.chat_lines: list[bytes] | None = None
        self.delay = 0.0
        self.authorization: str | None = None
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        assert self._httpd is not None
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}"

    def start(self) -> None:
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Handler, fake=self))
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def __init__(self, *args, fake: FakeOpenAI, **kwargs) -> None:
        self.fake = fake
        super().__init__(*args, **kwargs)

    def log_message(self, *args) -> None:
        pass

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path != "/models":
            self._json(404, {"error": "not found"})
            return
        self.fake.authorization = self.headers.get("Authorization")
        if self.fake.models_status != 200:
            self._json(self.fake.models_status, {"error": "broken"})
            return
        self._json(
            200,
            {"data": [{"id": "zeta"}, {"id": ""}, {"id": "alpha"}]},
        )

    def do_POST(self) -> None:
        if self.path != "/chat/completions":
            self._json(404, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)

        if self.fake.chat_status != 200:
            self._json(self.fake.chat_status, {"error": "broken"})
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        if self.fake.delay:
            time.sleep(self.fake.delay)

        lines = self.fake.chat_lines
        if lines is None:
            lines = [
                b'data: {"choices":[{"delta":{"content":"Hello"}}]}',
                b'data: {"choices":[{"delta":{"content":" world"}}]}',
                b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}',
            ]
        for line in lines:
            self.wfile.write(line + b"\n\n")
            self.wfile.flush()


@pytest.fixture()
def fake_openai() -> FakeOpenAI:
    server = FakeOpenAI()
    server.start()
    yield server
    server.stop()


def _provider(server: FakeOpenAI, *, key: str | None = "secret") -> OpenAIProvider:
    return OpenAIProvider(server.base_url, key, MODEL)


async def _collect(gen: Any) -> list[dict]:
    return [chunk async for chunk in gen]


def _stream_chunks(provider: OpenAIProvider) -> list[dict]:
    return asyncio.run(
        _collect(
            provider.stream(
                MODEL,
                [{"role": "user", "content": "Hi"}],
                temperature=0.7,
                max_tokens=100,
                timeout=5.0,
            )
        )
    )


# ---------------------------------------------------------------- models


def test_models_are_sorted_and_filtered(fake_openai: FakeOpenAI) -> None:
    models = asyncio.run(_provider(fake_openai).list_models())

    assert models == ["alpha", "zeta"]
    assert fake_openai.authorization == "Bearer secret"


def test_models_without_key_sends_no_authorisation(fake_openai: FakeOpenAI) -> None:
    asyncio.run(_provider(fake_openai, key=None).list_models())

    assert fake_openai.authorization is None


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (401, "API key"),
        (403, "API key"),
        (429, "too many requests"),
        (404, "does not know this model"),
        (500, "status 500"),
    ],
)
def test_status_errors_become_readable(fake_openai: FakeOpenAI, status: int, expected: str) -> None:
    fake_openai.models_status = status

    with pytest.raises(ProviderError) as info:
        asyncio.run(_provider(fake_openai).list_models())

    assert expected.lower() in str(info.value).lower()


def test_unreachable_provider() -> None:
    with pytest.raises(ProviderError) as info:
        asyncio.run(OpenAIProvider("http://127.0.0.1:9", None, MODEL).list_models())

    assert "not reachable" in str(info.value)


# ---------------------------------------------------------------- streaming


def test_stream_collects_text_and_done(fake_openai: FakeOpenAI) -> None:
    chunks = _stream_chunks(_provider(fake_openai))

    text = "".join(chunk.get("text", "") for chunk in chunks)
    assert text == "Hello world"
    assert chunks[-1] == {"done": True}


def test_stream_stops_at_done_marker(fake_openai: FakeOpenAI) -> None:
    fake_openai.chat_lines = [
        b'data: {"choices":[{"delta":{"content":"Hi"}}]}',
        b"data: [DONE]",
    ]

    chunks = _stream_chunks(_provider(fake_openai))

    assert [chunk.get("text") for chunk in chunks] == ["Hi", None]
    assert chunks[-1] == {"done": True}


def test_stream_skips_broken_lines(fake_openai: FakeOpenAI) -> None:
    fake_openai.chat_lines = [
        b": keep-alive",
        b"data: not json",
        b'data: {"choices":[{"delta":{"content":"Ok"}}]}',
        b"data: [DONE]",
    ]

    chunks = _stream_chunks(_provider(fake_openai))

    assert [chunk.get("text") for chunk in chunks] == ["Ok", None]


@pytest.mark.parametrize(
    ("status", "expected"),
    [(401, "API key"), (429, "too many requests"), (500, "status 500")],
)
def test_stream_status_errors(fake_openai: FakeOpenAI, status: int, expected: str) -> None:
    fake_openai.chat_status = status

    with pytest.raises(ProviderError) as info:
        _stream_chunks(_provider(fake_openai))

    assert expected.lower() in str(info.value).lower()


def test_stream_timeout(fake_openai: FakeOpenAI) -> None:
    fake_openai.delay = 0.6

    with pytest.raises(ProviderError) as info:
        asyncio.run(
            _collect(
                _provider(fake_openai).stream(
                    MODEL,
                    [{"role": "user", "content": "Hi"}],
                    temperature=0.7,
                    max_tokens=10,
                    timeout=0.2,
                )
            )
        )

    assert "in time" in str(info.value)


def test_stream_connection_error() -> None:
    with pytest.raises(ProviderError) as info:
        _stream_chunks(OpenAIProvider("http://127.0.0.1:9", None, MODEL))

    assert "Connection" in str(info.value)


# ---------------------------------------------------------------- Ollama provider


def test_ollama_provider_wraps_errors(fake_ollama: FakeOllama) -> None:
    provider = providers.OllamaProvider("http://127.0.0.1:9", MODEL, 2048)

    with pytest.raises(ProviderError):
        asyncio.run(provider.list_models())

    with pytest.raises(ProviderError):
        asyncio.run(
            _collect(
                provider.stream(
                    MODEL,
                    [{"role": "user", "content": "Hi"}],
                    temperature=0.7,
                    max_tokens=10,
                    timeout=1.0,
                )
            )
        )


def test_ollama_provider_streams_normalised(fake_ollama: FakeOllama) -> None:
    provider = providers.OllamaProvider(fake_ollama.base_url, "llama3.2", 2048)

    chunks = asyncio.run(
        _collect(
            provider.stream(
                "llama3.2",
                [{"role": "user", "content": "Hi"}],
                temperature=0.7,
                max_tokens=10,
                timeout=5.0,
            )
        )
    )

    text = "".join(chunk.get("text", "") for chunk in chunks)
    assert text == "Hello from the test server."
    assert chunks[-1]["done"] is True
    assert chunks[-1]["eval_count"] == 12
    assert fake_ollama.last_payload is not None
    assert fake_ollama.last_payload["options"]["num_ctx"] == 2048


# ---------------------------------------------------------------- registry


def test_registry_contains_only_ollama_without_openai(monkeypatch) -> None:
    patch = dataclasses.replace(real_settings, openai_base_url="")
    monkeypatch.setattr("app.providers.settings", patch)

    assert list(build_providers()) == ["ollama"]


def test_registry_adds_openai(monkeypatch) -> None:
    patch = dataclasses.replace(
        real_settings,
        openai_base_url="http://127.0.0.1:9",
        openai_api_key="k",
        openai_model=MODEL,
    )
    monkeypatch.setattr("app.providers.settings", patch)

    assert set(build_providers()) == {"ollama", "openai"}


def test_status_reports_missing_model(fake_ollama, monkeypatch) -> None:
    patch = dataclasses.replace(
        real_settings,
        ollama_base_url=fake_ollama.base_url,
        ollama_model="does-not-exist",
        openai_base_url="",
    )
    monkeypatch.setattr("app.providers.settings", patch)

    statuses = asyncio.run(provider_status())

    assert statuses[0].reachable is True
    assert statuses[0].detail is not None
    assert "does-not-exist" in statuses[0].detail


def test_status_reports_unreachable_provider(monkeypatch) -> None:
    patch = dataclasses.replace(
        real_settings,
        ollama_base_url="http://127.0.0.1:9",
        openai_base_url="",
    )
    monkeypatch.setattr("app.providers.settings", patch)

    statuses = asyncio.run(provider_status())

    assert statuses[0].reachable is False
    assert statuses[0].detail is not None
