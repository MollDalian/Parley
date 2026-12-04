"""Directe tests voor de Ollama-client, inclusief de foutpaden."""

from __future__ import annotations

import asyncio
import json

import pytest

from app.llm import OllamaError, _error_detail, list_models, stream_chat
from conftest import MODEL, FakeOllama

GEBRUIKER = [{"role": "user", "content": "Hoi"}]


async def _verzamel(gen) -> list[dict]:
    return [chunk async for chunk in gen]


def _stream(fake: FakeOllama, *, timeout: float = 5.0):
    return stream_chat(
        fake.base_url,
        MODEL,
        GEBRUIKER,
        temperature=0.7,
        max_tokens=16,
        timeout=timeout,
    )


# ---------------------------------------------------------------- foutdetails


def test_error_detail_gebruikt_json_fout() -> None:
    detail = _error_detail(500, json.dumps({"error": "iets stuk"}).encode())
    assert detail == "iets stuk"


def test_error_detail_valt_terug_op_tekst() -> None:
    detail = _error_detail(502, b"<html>bad gateway</html>")
    assert detail.startswith("HTTP 502")
    assert "bad gateway" in detail


def test_error_detail_negeert_json_zonder_errorveld() -> None:
    detail = _error_detail(400, b'{"iets": 1}')
    assert detail.startswith("HTTP 400")


# ---------------------------------------------------------------- list_models


def test_list_models_geeft_foutmelding_bij_serverfout(fake_ollama: FakeOllama) -> None:
    fake_ollama.tags_status = 500

    with pytest.raises(OllamaError) as info:
        asyncio.run(list_models(fake_ollama.base_url))

    assert "serverfout" in str(info.value)


def test_list_models_meldt_onbereikbare_server() -> None:
    with pytest.raises(OllamaError) as info:
        asyncio.run(list_models("http://127.0.0.1:9", timeout=1.0))

    assert "niet bereikbaar" in str(info.value)


def test_list_models_sorteert_en_filtert(fake_ollama: FakeOllama) -> None:
    fake_ollama.models = ["zeta:1b", "alfa:7b"]

    modellen = asyncio.run(list_models(fake_ollama.base_url))

    assert modellen == ["alfa:7b", "zeta:1b"]


# ---------------------------------------------------------------- stream_chat


def test_stream_chat_geeft_fout_bij_serverfout(fake_ollama: FakeOllama) -> None:
    fake_ollama.chat_status = 500

    with pytest.raises(OllamaError) as info:
        asyncio.run(_verzamel(_stream(fake_ollama)))

    assert "Ollama-fout" in str(info.value)


def test_stream_chat_slaat_lege_en_kapotte_regels_over(fake_ollama: FakeOllama) -> None:
    fake_ollama.chat_lines = [
        b"",
        b"dit is geen json",
        json.dumps({"message": {"content": "ok"}, "done": True}).encode(),
    ]

    chunks = asyncio.run(_verzamel(_stream(fake_ollama)))

    assert chunks == [{"message": {"content": "ok"}, "done": True}]


def test_stream_chat_stopt_bij_error_chunk(fake_ollama: FakeOllama) -> None:
    fake_ollama.chat_lines = [json.dumps({"error": "model overbelast"}).encode()]

    with pytest.raises(OllamaError) as info:
        asyncio.run(_verzamel(_stream(fake_ollama)))

    assert "model overbelast" in str(info.value)


def test_stream_chat_meldt_timeout(fake_ollama: FakeOllama) -> None:
    fake_ollama.delay_before_first = 1.0

    with pytest.raises(OllamaError) as info:
        asyncio.run(_verzamel(_stream(fake_ollama, timeout=0.2)))

    assert "niet op tijd" in str(info.value)


def test_stream_chat_meldt_verbindingsfout() -> None:
    async def _leeg() -> list[dict]:
        return await _verzamel(
            stream_chat(
                "http://127.0.0.1:9",
                MODEL,
                GEBRUIKER,
                temperature=0.7,
                max_tokens=16,
                timeout=2.0,
            )
        )

    with pytest.raises(OllamaError) as info:
        asyncio.run(_leeg())

    assert "Verbinding" in str(info.value)


def test_stream_chat_meldt_ontbrekend_model(fake_ollama: FakeOllama) -> None:
    async def _leeg() -> list[dict]:
        return await _verzamel(
            stream_chat(
                fake_ollama.base_url,
                "bestaat-niet",
                GEBRUIKER,
                temperature=0.7,
                max_tokens=16,
                timeout=4.0,
            )
        )

    with pytest.raises(OllamaError) as info:
        asyncio.run(_leeg())

    assert "ollama pull bestaat-niet" in str(info.value)
