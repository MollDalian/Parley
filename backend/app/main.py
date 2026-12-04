"""HTTP-laag: health, modellen en de streaming chat-endpoint."""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import AsyncIterator, Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .config import settings
from .llm import OllamaError, list_models, stream_chat

logger = logging.getLogger("chat.api")

app = FastAPI(title="Chat AI API", version=__version__)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    # Ruime harde grens; de vriendelijke limiet loopt via MAX_INPUT_CHARS (413).
    content: str = Field(min_length=1, max_length=50_000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1)
    model: str | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)


def _sse(event: str, data: dict) -> str:
    """Eén Server-Sent Event. JSON voorkomt dat newlines het frame breken."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def model_beschikbaar(geconfigureerd: str, modellen: list[str]) -> bool:
    """Ollama noemt het standaardlabel 'naam:latest'; vergelijk ook zonder tag."""
    if geconfigureerd in modellen:
        return True
    zonder_tag = geconfigureerd.split(":", 1)[0]
    return any(model.split(":", 1)[0] == zonder_tag for model in modellen)


@app.get("/api/health")
async def health() -> dict:
    payload: dict = {
        "status": "ok",
        "version": __version__,
        "model": settings.ollama_model,
        "base_url": settings.ollama_base_url,
        "ollama_reachable": False,
        "models": [],
        "model_available": False,
        "max_input_chars": settings.max_input_chars,
        "max_messages": settings.max_messages,
    }
    try:
        models = await list_models(settings.ollama_base_url)
    except OllamaError as exc:
        payload.update(status="degraded", detail=str(exc))
        return payload

    payload.update(
        ollama_reachable=True,
        models=models,
        model_available=model_beschikbaar(settings.ollama_model, models),
    )
    if not payload["model_available"]:
        payload["detail"] = (
            f"Model '{settings.ollama_model}' staat niet in de lijst. "
            f"Voer uit: ollama pull {settings.ollama_model}"
        )
    return payload


@app.get("/api/models")
async def models() -> dict:
    try:
        available = await list_models(settings.ollama_base_url)
    except OllamaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"models": available, "default": settings.ollama_model}


async def _event_stream(
    model: str,
    upstream: list[dict[str, str]],
    temperature: float,
) -> AsyncIterator[str]:
    """Zet de NDJSON-stream van Ollama om naar SSE-events."""
    produced = 0
    try:
        yield _sse("start", {"model": model})
        async for chunk in stream_chat(
            settings.ollama_base_url,
            model,
            upstream,
            temperature=temperature,
            max_tokens=settings.max_tokens,
            timeout=settings.request_timeout,
        ):
            text = (chunk.get("message") or {}).get("content") or ""
            if text:
                produced += len(text)
                yield _sse("delta", {"text": text})
            if chunk.get("done"):
                yield _sse(
                    "done",
                    {
                        "model": model,
                        "chars": produced,
                        "eval_count": chunk.get("eval_count"),
                        "prompt_eval_count": chunk.get("prompt_eval_count"),
                        "total_duration_ms": round(
                            (chunk.get("total_duration") or 0) / 1_000_000
                        ),
                    },
                )
                return
        # Upstream sloot af zonder expliciete done-chunk.
        yield _sse("done", {"model": model, "chars": produced})
    except asyncio.CancelledError:
        # Client stopte met streamen of verbrak de verbinding.
        logger.info("Chat-stream geannuleerd door de client.")
        raise
    except OllamaError as exc:
        logger.warning("Ollama-fout tijdens stream: %s", exc)
        yield _sse("error", {"message": str(exc)})
    except Exception as exc:  # noqa: BLE001 - laatste vangnet voor de stream
        logger.exception("Onverwachte fout tijdens stream")
        yield _sse("error", {"message": f"Onverwachte fout: {exc}"})


@app.post("/api/chat")
async def chat(payload: ChatRequest) -> StreamingResponse:
    if payload.messages[-1].role != "user":
        raise HTTPException(
            status_code=400,
            detail="Het laatste bericht moet van de gebruiker zijn.",
        )
    if len(payload.messages) > settings.max_messages:
        raise HTTPException(
            status_code=413,
            detail=f"Te veel berichten in het gesprek (max {settings.max_messages}).",
        )

    total_chars = sum(len(m.content) for m in payload.messages)
    if total_chars > settings.max_input_chars:
        raise HTTPException(
            status_code=413,
            detail=(
                f"Het gesprek is te lang ({total_chars} tekens, "
                f"max {settings.max_input_chars}). Start een nieuw gesprek."
            ),
        )

    model = (payload.model or settings.ollama_model).strip() or settings.ollama_model
    temperature = settings.temperature if payload.temperature is None else payload.temperature

    upstream: list[dict[str, str]] = [
        {"role": "system", "content": settings.system_prompt}
    ]
    upstream.extend({"role": m.role, "content": m.content} for m in payload.messages)

    return StreamingResponse(
        _event_stream(model, upstream, temperature),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/")
async def root() -> Response:
    """In productie de gebouwde frontend; in dev een verwijzing naar de API."""
    index = settings.frontend_dist / "index.html"
    if index.is_file():
        return FileResponse(index, media_type="text/html")
    return JSONResponse(
        {
            "name": "Chat AI API",
            "version": __version__,
            "docs": "/docs",
            "frontend": "Start de frontend met: cd frontend && npm run dev",
        }
    )


def mount_frontend(application: FastAPI, dist: Path) -> bool:
    """Serveert de gebouwde frontend als die bestaat (productiemodus, één poort)."""
    if not dist.is_dir():
        return False
    application.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return True


mount_frontend(app, settings.frontend_dist)
