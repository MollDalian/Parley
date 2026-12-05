"""Direct tests for the Ollama client, including the error paths."""

from __future__ import annotations

import asyncio
import json

import pytest

from app.llm import OllamaError, _error_detail, list_models, stream_chat
from conftest import MODEL, FakeOllama

MESSAGES = [{"role": "user", "content": "Hi"}]


async def _collect(gen) -> list[dict]:
    return [chunk async for chunk in gen]


def _stream(fake: FakeOllama, *, timeout: float = 5.0):
    return stream_chat(
        fake.base_url,
        MODEL,
        MESSAGES,
        temperature=0.7,
        max_tokens=16,
        num_ctx=2048,
        timeout=timeout,
    )


# ---------------------------------------------------------------- error details


def test_error_detail_uses_json_error() -> None:
    detail = _error_detail(500, json.dumps({"error": "something broke"}).encode())
    assert detail == "something broke"


def test_error_detail_falls_back_to_text() -> None:
    detail = _error_detail(502, b"<html>bad gateway</html>")
    assert detail.startswith("HTTP 502")
    assert "bad gateway" in detail


def test_error_detail_ignores_json_without_error_field() -> None:
    detail = _error_detail(400, b'{"other": 1}')
    assert detail.startswith("HTTP 400")


# ---------------------------------------------------------------- list_models


def test_list_models_reports_server_error(fake_ollama: FakeOllama) -> None:
    fake_ollama.tags_status = 500

    with pytest.raises(OllamaError) as info:
        asyncio.run(list_models(fake_ollama.base_url))

    assert "server error" in str(info.value)


def test_list_models_reports_unreachable_server() -> None:
    with pytest.raises(OllamaError) as info:
        asyncio.run(list_models("http://127.0.0.1:9", timeout=1.0))

    assert "not reachable" in str(info.value)


def test_list_models_sorts_and_filters(fake_ollama: FakeOllama) -> None:
    fake_ollama.models = ["zeta:1b", "alpha:7b"]

    models = asyncio.run(list_models(fake_ollama.base_url))

    assert models == ["alpha:7b", "zeta:1b"]


# ---------------------------------------------------------------- stream_chat


def test_stream_chat_sends_history_and_context_window(fake_ollama: FakeOllama) -> None:
    asyncio.run(_collect(_stream(fake_ollama)))

    assert fake_ollama.last_payload is not None
    assert fake_ollama.last_payload["messages"] == MESSAGES
    assert fake_ollama.last_payload["options"]["num_ctx"] == 2048


def test_stream_chat_raises_on_server_error(fake_ollama: FakeOllama) -> None:
    fake_ollama.chat_status = 500

    with pytest.raises(OllamaError) as info:
        asyncio.run(_collect(_stream(fake_ollama)))

    assert "Ollama error" in str(info.value)


def test_stream_chat_skips_empty_and_broken_lines(fake_ollama: FakeOllama) -> None:
    fake_ollama.chat_lines = [
        b"",
        b"this is not json",
        json.dumps({"message": {"content": "ok"}, "done": True}).encode(),
    ]

    chunks = asyncio.run(_collect(_stream(fake_ollama)))

    assert chunks == [{"message": {"content": "ok"}, "done": True}]


def test_stream_chat_stops_on_error_chunk(fake_ollama: FakeOllama) -> None:
    fake_ollama.chat_lines = [json.dumps({"error": "model overloaded"}).encode()]

    with pytest.raises(OllamaError) as info:
        asyncio.run(_collect(_stream(fake_ollama)))

    assert "model overloaded" in str(info.value)


def test_stream_chat_reports_timeout(fake_ollama: FakeOllama) -> None:
    fake_ollama.delay_before_first = 1.0

    with pytest.raises(OllamaError) as info:
        asyncio.run(_collect(_stream(fake_ollama, timeout=0.2)))

    assert "in time" in str(info.value)


def test_stream_chat_reports_connection_error() -> None:
    async def _consume() -> list[dict]:
        return await _collect(
            stream_chat(
                "http://127.0.0.1:9",
                MODEL,
                MESSAGES,
                temperature=0.7,
                max_tokens=16,
                num_ctx=2048,
                timeout=2.0,
            )
        )

    with pytest.raises(OllamaError) as info:
        asyncio.run(_consume())

    assert "Connection" in str(info.value)


def test_stream_chat_reports_missing_model(fake_ollama: FakeOllama) -> None:
    async def _consume() -> list[dict]:
        return await _collect(
            stream_chat(
                fake_ollama.base_url,
                "does-not-exist",
                MESSAGES,
                temperature=0.7,
                max_tokens=16,
                num_ctx=2048,
                timeout=4.0,
            )
        )

    with pytest.raises(OllamaError) as info:
        asyncio.run(_consume())

    assert "ollama pull does-not-exist" in str(info.value)
