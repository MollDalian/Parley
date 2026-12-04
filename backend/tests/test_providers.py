"""Tests voor de provider-laag: Ollama en OpenAI-compatibel."""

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
from app.providers import OpenAIProvider, ProviderError, bouw_providers, provider_status

MODEL = "test-model"


class NepOpenAI:
    """Kleine OpenAI-compatibele server voor de tests."""

    def __init__(self) -> None:
        self.models_status = 200
        self.chat_status = 200
        self.chat_lines: list[bytes] | None = None
        self.delay = 0.0
        self.autorisatie: str | None = None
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

    def __init__(self, *args, fake: NepOpenAI, **kwargs) -> None:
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
        self.fake.autorisatie = self.headers.get("Authorization")
        if self.fake.models_status != 200:
            self._json(self.fake.models_status, {"error": "stuk"})
            return
        self._json(
            200,
            {"data": [{"id": "zeta"}, {"id": ""}, {"id": "alfa"}]},
        )

    def do_POST(self) -> None:
        if self.path != "/chat/completions":
            self._json(404, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)

        if self.fake.chat_status != 200:
            self._json(self.fake.chat_status, {"error": "stuk"})
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        if self.fake.delay:
            time.sleep(self.fake.delay)

        regels = self.fake.chat_lines
        if regels is None:
            regels = [
                b'data: {"choices":[{"delta":{"content":"Hallo"}}]}',
                b'data: {"choices":[{"delta":{"content":" wereld"}}]}',
                b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}',
            ]
        for regel in regels:
            self.wfile.write(regel + b"\n\n")
            self.wfile.flush()


@pytest.fixture()
def nep_openai() -> NepOpenAI:
    server = NepOpenAI()
    server.start()
    yield server
    server.stop()


def _provider(server: NepOpenAI, *, sleutel: str | None = "geheim") -> OpenAIProvider:
    return OpenAIProvider(server.base_url, sleutel, MODEL)


async def _verzamel(gen: Any) -> list[dict]:
    return [chunk async for chunk in gen]


def _stream_chunks(provider: OpenAIProvider) -> list[dict]:
    return asyncio.run(
        _verzamel(
            provider.stream(
                MODEL,
                [{"role": "user", "content": "Hoi"}],
                temperature=0.7,
                max_tokens=100,
                timeout=5.0,
            )
        )
    )


# ---------------------------------------------------------------- modellen


def test_modellen_worden_gesorteerd_en_gefilterd(nep_openai: NepOpenAI) -> None:
    modellen = asyncio.run(_provider(nep_openai).list_models())

    assert modellen == ["alfa", "zeta"]
    assert nep_openai.autorisatie == "Bearer geheim"


def test_modellen_zonder_sleutel_stuurt_geen_autorisatie(nep_openai: NepOpenAI) -> None:
    asyncio.run(_provider(nep_openai, sleutel=None).list_models())

    assert nep_openai.autorisatie is None


@pytest.mark.parametrize(
    ("status", "verwacht"),
    [
        (401, "API-sleutel"),
        (403, "API-sleutel"),
        (429, "te veel verzoeken"),
        (404, "kent dit model"),
        (500, "status 500"),
    ],
)
def test_statusfouten_worden_begrijpelijk(
    nep_openai: NepOpenAI, status: int, verwacht: str
) -> None:
    nep_openai.models_status = status

    with pytest.raises(ProviderError) as info:
        asyncio.run(_provider(nep_openai).list_models())

    assert verwacht.lower() in str(info.value).lower()


def test_onbereikbare_provider() -> None:
    with pytest.raises(ProviderError) as info:
        asyncio.run(OpenAIProvider("http://127.0.0.1:9", None, MODEL).list_models())

    assert "niet bereikbaar" in str(info.value)


# ---------------------------------------------------------------- streamen


def test_stream_verzamelt_tekst_en_done(nep_openai: NepOpenAI) -> None:
    chunks = _stream_chunks(_provider(nep_openai))

    tekst = "".join(chunk.get("text", "") for chunk in chunks)
    assert tekst == "Hallo wereld"
    assert chunks[-1] == {"done": True}


def test_stream_stopt_bij_done_marker(nep_openai: NepOpenAI) -> None:
    nep_openai.chat_lines = [
        b'data: {"choices":[{"delta":{"content":"Hoi"}}]}',
        b"data: [DONE]",
    ]

    chunks = _stream_chunks(_provider(nep_openai))

    assert [chunk.get("text") for chunk in chunks] == ["Hoi", None]
    assert chunks[-1] == {"done": True}


def test_stream_slaat_kapotte_regels_over(nep_openai: NepOpenAI) -> None:
    nep_openai.chat_lines = [
        b": keep-alive",
        b"data: geen json",
        b'data: {"choices":[{"delta":{"content":"Ok"}}]}',
        b"data: [DONE]",
    ]

    chunks = _stream_chunks(_provider(nep_openai))

    assert [chunk.get("text") for chunk in chunks] == ["Ok", None]


@pytest.mark.parametrize(
    ("status", "verwacht"),
    [(401, "API-sleutel"), (429, "te veel verzoeken"), (500, "status 500")],
)
def test_stream_statusfouten(nep_openai: NepOpenAI, status: int, verwacht: str) -> None:
    nep_openai.chat_status = status

    with pytest.raises(ProviderError) as info:
        _stream_chunks(_provider(nep_openai))

    assert verwacht.lower() in str(info.value).lower()


def test_stream_timeout(nep_openai: NepOpenAI) -> None:
    nep_openai.delay = 0.6

    with pytest.raises(ProviderError) as info:
        asyncio.run(
            _verzamel(
                _provider(nep_openai).stream(
                    MODEL,
                    [{"role": "user", "content": "Hoi"}],
                    temperature=0.7,
                    max_tokens=10,
                    timeout=0.2,
                )
            )
        )

    assert "niet op tijd" in str(info.value)


def test_stream_verbindingsfout() -> None:
    with pytest.raises(ProviderError) as info:
        _stream_chunks(OpenAIProvider("http://127.0.0.1:9", None, MODEL))

    assert "Verbinding" in str(info.value)


# ---------------------------------------------------------------- Ollama-provider


def test_ollama_provider_wikkelt_fouten(fake_ollama, monkeypatch) -> None:
    provider = providers.OllamaProvider("http://127.0.0.1:9", MODEL)

    with pytest.raises(ProviderError):
        asyncio.run(provider.list_models())

    with pytest.raises(ProviderError):
        asyncio.run(
            _verzamel(
                provider.stream(
                    MODEL,
                    [{"role": "user", "content": "Hoi"}],
                    temperature=0.7,
                    max_tokens=10,
                    timeout=1.0,
                )
            )
        )


def test_ollama_provider_streamt_genormaliseerd(fake_ollama) -> None:
    provider = providers.OllamaProvider(fake_ollama.base_url, "llama3.2")

    chunks = asyncio.run(
        _verzamel(
            provider.stream(
                "llama3.2",
                [{"role": "user", "content": "Hoi"}],
                temperature=0.7,
                max_tokens=10,
                timeout=5.0,
            )
        )
    )

    tekst = "".join(chunk.get("text", "") for chunk in chunks)
    assert tekst == "Hallo vanaf de testserver."
    assert chunks[-1]["done"] is True
    assert chunks[-1]["eval_count"] == 12


# ---------------------------------------------------------------- registry


def test_registry_bevat_alleen_ollama_zonder_openai(monkeypatch) -> None:
    patch = dataclasses.replace(real_settings, openai_base_url="")
    monkeypatch.setattr("app.providers.settings", patch)

    assert list(bouw_providers()) == ["ollama"]


def test_registry_voegt_openai_toe(monkeypatch) -> None:
    patch = dataclasses.replace(
        real_settings,
        openai_base_url="http://127.0.0.1:9",
        openai_api_key="k",
        openai_model=MODEL,
    )
    monkeypatch.setattr("app.providers.settings", patch)

    assert set(bouw_providers()) == {"ollama", "openai"}


def test_status_meldt_ontbrekend_model(fake_ollama, monkeypatch) -> None:
    patch = dataclasses.replace(
        real_settings,
        ollama_base_url=fake_ollama.base_url,
        ollama_model="bestaat-niet",
        openai_base_url="",
    )
    monkeypatch.setattr("app.providers.settings", patch)

    statuses = asyncio.run(provider_status())

    assert statuses[0].reachable is True
    assert statuses[0].detail is not None
    assert "bestaat-niet" in statuses[0].detail


def test_status_meldt_onbereikbare_provider(monkeypatch) -> None:
    patch = dataclasses.replace(
        real_settings,
        ollama_base_url="http://127.0.0.1:9",
        openai_base_url="",
    )
    monkeypatch.setattr("app.providers.settings", patch)

    statuses = asyncio.run(provider_status())

    assert statuses[0].reachable is False
    assert statuses[0].detail is not None
