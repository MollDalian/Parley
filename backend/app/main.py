"""HTTP-laag: health, modellen en de streaming chat-endpoint."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from . import __version__, db, repository
from .config import settings
from .db import get_session
from .llm import OllamaError, list_models, stream_chat
from .models import Conversation
from .schemas import ConversationCreate, ConversationDetail, ConversationOut, ConversationUpdate

logger = logging.getLogger("chat.api")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await db.init_db()
    yield
    await db.sluit_db()


app = FastAPI(title="Chat AI API", version=__version__, lifespan=lifespan)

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
    # Met een conversation_id wordt het gesprek in de database bijgehouden.
    conversation_id: str | None = None


def _sse(event: str, data: dict[str, Any]) -> str:
    """EÃ©n Server-Sent Event. JSON voorkomt dat newlines het frame breken."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def model_beschikbaar(geconfigureerd: str, modellen: list[str]) -> bool:
    """Ollama noemt het standaardlabel 'naam:latest'; vergelijk ook zonder tag."""
    if geconfigureerd in modellen:
        return True
    zonder_tag = geconfigureerd.split(":", 1)[0]
    return any(model.split(":", 1)[0] == zonder_tag for model in modellen)


@app.get("/api/health")
async def health() -> dict[str, Any]:
    payload: dict[str, Any] = {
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
async def models() -> dict[str, Any]:
    try:
        available = await list_models(settings.ollama_base_url)
    except OllamaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"models": available, "default": settings.ollama_model}


async def _event_stream(
    model: str,
    upstream: list[dict[str, str]],
    temperature: float,
    *,
    sessie: AsyncSession | None = None,
    conversation_id: str | None = None,
) -> AsyncIterator[str]:
    """Zet de NDJSON-stream van Ollama om naar SSE-events."""
    produced = 0
    antwoord = ""

    async def bewaar(*, gestopt: bool = False) -> None:
        """Slaat het antwoord op; een fout hier mag de stream niet breken."""
        if sessie is None or conversation_id is None or not antwoord.strip():
            return
        try:
            await repository.add_message(
                sessie, conversation_id, "assistant", antwoord, stopped=gestopt
            )
        except Exception:
            logger.exception("Kon het antwoord niet opslaan")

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
                antwoord += text
                yield _sse("delta", {"text": text})
            if chunk.get("done"):
                await bewaar()
                yield _sse(
                    "done",
                    {
                        "model": model,
                        "chars": produced,
                        "eval_count": chunk.get("eval_count"),
                        "prompt_eval_count": chunk.get("prompt_eval_count"),
                        "total_duration_ms": round((chunk.get("total_duration") or 0) / 1_000_000),
                    },
                )
                return
        # Upstream sloot af zonder expliciete done-chunk.
        await bewaar()
        yield _sse("done", {"model": model, "chars": produced})
    except asyncio.CancelledError:
        # Client stopte met streamen of verbrak de verbinding.
        logger.info("Chat-stream geannuleerd door de client.")
        await bewaar(gestopt=True)
        raise
    except OllamaError as exc:
        logger.warning("Ollama-fout tijdens stream: %s", exc)
        yield _sse("error", {"message": str(exc)})
    except Exception as exc:
        logger.exception("Onverwachte fout tijdens stream")
        yield _sse("error", {"message": f"Onverwachte fout: {exc}"})


@app.post("/api/chat")
async def chat(
    payload: ChatRequest,
    sessie: Annotated[AsyncSession, Depends(get_session)],
) -> StreamingResponse:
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

    gesprek = None
    if payload.conversation_id is not None:
        gesprek = await repository.get_conversation(sessie, payload.conversation_id)
        if gesprek is None:
            raise HTTPException(status_code=404, detail="Gesprek niet gevonden.")

        is_nieuw = not await repository.heeft_berichten(sessie, gesprek.id)
        await repository.add_message(sessie, gesprek.id, "user", payload.messages[-1].content)
        if is_nieuw:
            gesprek.title = repository.titel_uit_bericht(payload.messages[-1].content)
        gesprek.model = model
        await sessie.commit()

    upstream: list[dict[str, str]] = [{"role": "system", "content": settings.system_prompt}]
    upstream.extend({"role": m.role, "content": m.content} for m in payload.messages)

    return StreamingResponse(
        _event_stream(
            model,
            upstream,
            temperature,
            sessie=sessie,
            conversation_id=gesprek.id if gesprek is not None else None,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/conversations", response_model=ConversationOut, status_code=201)
async def maak_gesprek(
    payload: ConversationCreate,
    sessie: Annotated[AsyncSession, Depends(get_session)],
) -> Conversation:
    return await repository.create_conversation(sessie, title=payload.title, model=payload.model)


@app.get("/api/conversations", response_model=list[ConversationOut])
async def lijst_gesprekken(
    sessie: Annotated[AsyncSession, Depends(get_session)],
    q: str | None = Query(default=None, max_length=200),
    limiet: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[Conversation]:
    return await repository.list_conversations(sessie, zoek=q, limiet=limiet, offset=offset)


@app.get("/api/conversations/{conversation_id}", response_model=ConversationDetail)
async def haal_gesprek(
    conversation_id: str,
    sessie: Annotated[AsyncSession, Depends(get_session)],
) -> Conversation:
    gesprek = await repository.get_conversation_met_berichten(sessie, conversation_id)
    if gesprek is None:
        raise HTTPException(status_code=404, detail="Gesprek niet gevonden.")
    return gesprek


@app.patch("/api/conversations/{conversation_id}", response_model=ConversationOut)
async def wijzig_gesprek(
    conversation_id: str,
    payload: ConversationUpdate,
    sessie: Annotated[AsyncSession, Depends(get_session)],
) -> Conversation:
    if payload.title is None and payload.pinned is None:
        raise HTTPException(
            status_code=400,
            detail="Geef minstens een titel of een pin-status mee.",
        )
    gesprek = await repository.update_conversation(
        sessie, conversation_id, title=payload.title, pinned=payload.pinned
    )
    if gesprek is None:
        raise HTTPException(status_code=404, detail="Gesprek niet gevonden.")
    return gesprek


@app.delete("/api/conversations/{conversation_id}", status_code=204)
async def verwijder_gesprek(
    conversation_id: str,
    sessie: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    verwijderd = await repository.delete_conversation(sessie, conversation_id)
    if not verwijderd:
        raise HTTPException(status_code=404, detail="Gesprek niet gevonden.")
    return Response(status_code=204)


@app.get("/api/conversations/{conversation_id}/export")
async def exporteer_gesprek(
    conversation_id: str,
    sessie: Annotated[AsyncSession, Depends(get_session)],
    formaat: Literal["md", "json"] = "md",
) -> Response:
    gesprek = await repository.get_conversation_met_berichten(sessie, conversation_id)
    if gesprek is None:
        raise HTTPException(status_code=404, detail="Gesprek niet gevonden.")

    bestandsnaam = f"gesprek-{gesprek.id}.{formaat}"
    headers = {"Content-Disposition": f'attachment; filename="{bestandsnaam}"'}

    if formaat == "json":
        inhoud = json.dumps(repository.als_json(gesprek), ensure_ascii=False, indent=2)
        return Response(inhoud, media_type="application/json", headers=headers)

    return Response(
        repository.als_markdown(gesprek),
        media_type="text/markdown; charset=utf-8",
        headers=headers,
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
    """Serveert de gebouwde frontend als die bestaat (productiemodus, Ã©Ã©n poort)."""
    if not dist.is_dir():
        return False
    application.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return True


mount_frontend(app, settings.frontend_dist)
