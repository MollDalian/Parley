"""Embeddings via Ollama (/api/embed)."""

from __future__ import annotations

from typing import Any

import httpx

from .config import settings


class EmbeddingError(RuntimeError):
    """Embeddings konden niet worden opgehaald."""


# Ollama krijgt liever niet honderden teksten in één verzoek.
BATCH = 32


async def embed(teksten: list[str], *, timeout: float = 60.0) -> list[list[float]]:
    """Zet teksten om in vectoren, in porties."""
    vectoren: list[list[float]] = []
    for start in range(0, len(teksten), BATCH):
        vectoren.extend(await _embed_portie(teksten[start : start + BATCH], timeout=timeout))
    return vectoren


async def _embed_portie(teksten: list[str], *, timeout: float = 60.0) -> list[list[float]]:

    url = f"{settings.ollama_base_url}/api/embed"
    payload: dict[str, Any] = {"model": settings.embed_model, "input": teksten}

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(url, json=payload)
    except httpx.HTTPError as error:
        raise EmbeddingError(f"Ollama is niet bereikbaar op {settings.ollama_base_url}.") from error

    if response.status_code == 404:
        raise EmbeddingError(
            f"Embedding-model '{settings.embed_model}' is niet geïnstalleerd. "
            f"Voer uit: ollama pull {settings.embed_model}"
        )
    if response.status_code >= 400:
        raise EmbeddingError(f"Ollama gaf status {response.status_code} bij embeddings.")

    try:
        data = response.json()
    except ValueError as error:
        raise EmbeddingError("Ollama gaf geen geldige JSON bij embeddings.") from error

    vectoren = data.get("embeddings")
    if not isinstance(vectoren, list) or len(vectoren) != len(teksten):
        raise EmbeddingError("Ollama gaf een onverwacht aantal embeddings terug.")

    return [[float(waarde) for waarde in vector] for vector in vectoren]
