"""Embeddings via Ollama (/api/embed)."""

from __future__ import annotations

from typing import Any

import httpx

from .config import settings


class EmbeddingError(RuntimeError):
    """Embeddings could not be fetched."""


# Ollama prefers not to get hundreds of texts in one request.
BATCH = 32


async def embed(texts: list[str], *, timeout: float = 60.0) -> list[list[float]]:
    """Turn texts into vectors, in batches."""
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH):
        vectors.extend(await _embed_batch(texts[start : start + BATCH], timeout=timeout))
    return vectors


async def _embed_batch(texts: list[str], *, timeout: float = 60.0) -> list[list[float]]:
    url = f"{settings.ollama_base_url}/api/embed"
    payload: dict[str, Any] = {"model": settings.embed_model, "input": texts}

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(url, json=payload)
    except httpx.HTTPError as error:
        raise EmbeddingError(f"Ollama is not reachable at {settings.ollama_base_url}.") from error

    if response.status_code == 404:
        raise EmbeddingError(
            f"Embedding model '{settings.embed_model}' is not installed. "
            f"Run: ollama pull {settings.embed_model}"
        )
    if response.status_code >= 400:
        raise EmbeddingError(f"Ollama returned status {response.status_code} for embeddings.")

    try:
        data = response.json()
    except ValueError as error:
        raise EmbeddingError("Ollama returned invalid JSON for embeddings.") from error

    vectors = data.get("embeddings")
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise EmbeddingError("Ollama returned an unexpected number of embeddings.")

    return [[float(value) for value in vector] for vector in vectors]
