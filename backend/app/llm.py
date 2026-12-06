"""Thin client around the Ollama HTTP API (/api/chat, /api/tags)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx


class OllamaError(RuntimeError):
    """Ollama is unreachable or returned an error."""


def _error_detail(status: int, body: bytes) -> str:
    text = body.decode("utf-8", errors="replace").strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict) and parsed.get("error"):
            return str(parsed["error"])
    except json.JSONDecodeError:
        pass
    return f"HTTP {status}: {text[:300]}"


async def list_models(base_url: str, timeout: float = 4.0) -> list[str]:
    """The models on the Ollama server that can chat."""
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(f"{base_url}/api/tags")
    except httpx.HTTPError as exc:
        raise OllamaError(
            f"Ollama is not reachable at {base_url}. Is `ollama serve` running?"
        ) from exc

    if response.status_code != 200:
        raise OllamaError(_error_detail(response.status_code, response.content))

    data = response.json()
    # Embedding models report no "completion" capability. Older Ollama versions
    # report no capabilities at all; then every model is listed.
    models = [
        m["name"]
        for m in data.get("models", [])
        if m.get("name") and "completion" in m.get("capabilities", ["completion"])
    ]
    return sorted(models)


async def stream_chat(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    temperature: float,
    max_tokens: int,
    num_ctx: int,
    timeout: float,
) -> AsyncIterator[dict[str, Any]]:
    """Stream NDJSON chunks from Ollama.

    Each chunk is a dict like {"message": {"content": "..."}, "done": False}.
    """
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
            "num_ctx": num_ctx,
        },
    }
    limits = httpx.Timeout(timeout, connect=5.0, write=30.0, pool=5.0)

    async with httpx.AsyncClient(timeout=limits) as client:
        try:
            async with client.stream("POST", f"{base_url}/api/chat", json=payload) as response:
                if response.status_code >= 400:
                    body = await response.aread()
                    detail = _error_detail(response.status_code, body)
                    if response.status_code == 404 and "not found" in detail.lower():
                        raise OllamaError(
                            f"Model '{model}' is not installed. Run: ollama pull {model}"
                        )
                    raise OllamaError(f"Ollama error: {detail}")

                async for raw_line in response.aiter_lines():
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("error"):
                        raise OllamaError(f"Ollama: {chunk['error']}")
                    yield chunk
        except httpx.TimeoutException as exc:
            raise OllamaError(
                "The Ollama server did not respond in time. "
                "Try a smaller model or increase REQUEST_TIMEOUT."
            ) from exc
        except httpx.HTTPError as exc:
            raise OllamaError(f"Connection to Ollama failed: {exc}") from exc
