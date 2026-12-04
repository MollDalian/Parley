"""HTTP-laag: health, modellen en de streaming chat-endpoint."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal

import anyio
from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from . import __version__, db, providers, repository
from .chunking import hak_in_stukken
from .config import settings
from .db import get_session
from .documents import DocumentError, lees_document
from .embeddings import EmbeddingError, embed
from .models import Conversation, Document
from .providers import ProviderError
from .ratelimit import begrens
from .schemas import (
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    ConversationUpdate,
    DocumentOut,
)
from .search import rangschik

logger = logging.getLogger("chat.api")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await db.init_db()
    yield
    await db.sluit_db()


app = FastAPI(title="Chat AI API", version=__version__, lifespan=lifespan)


@app.middleware("http")
async def beveiligingsheaders(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Basishygiëne voor een publiek bereikbare demo."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    return response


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
    provider: str | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    # Bij opnieuw genereren vervangt het antwoord het vorige in plaats van erbij te komen.
    regenerate: bool = False
    # Gebruik de geüploade documenten als context (RAG).
    use_documents: bool = False
    # Met een conversation_id wordt het gesprek in de database bijgehouden.
    conversation_id: str | None = None


def _sse(event: str, data: dict[str, Any]) -> str:
    """Eén Server-Sent Event. JSON voorkomt dat newlines het frame breken."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def model_beschikbaar(model: str, modellen: list[str]) -> bool:
    return providers.model_beschikbaar(model, modellen)


def _status_dicts(statuses: list[providers.ProviderStatus]) -> list[dict[str, Any]]:
    return [
        {
            "name": status.name,
            "label": status.label,
            "reachable": status.reachable,
            "models": status.models,
            "default_model": status.default_model,
            "detail": status.detail,
        }
        for status in statuses
    ]


@app.get("/api/health")
async def health() -> dict[str, Any]:
    statuses = await providers.provider_status()
    ollama = next(status for status in statuses if status.name == "ollama")
    bereikbaar = [status for status in statuses if status.reachable]

    payload: dict[str, Any] = {
        "status": "ok" if bereikbaar else "degraded",
        "version": __version__,
        "model": ollama.default_model,
        "base_url": settings.ollama_base_url,
        "ollama_reachable": ollama.reachable,
        "models": ollama.models,
        "model_available": ollama.reachable and ollama.detail is None,
        "max_input_chars": settings.max_input_chars,
        "max_messages": settings.max_messages,
        "providers": _status_dicts(statuses),
    }
    if not bereikbaar:
        payload["detail"] = (
            "; ".join(status.detail for status in statuses if status.detail)
            or "Geen enkele provider is bereikbaar."
        )
    elif not payload["model_available"]:
        payload["detail"] = ollama.detail
    return payload


@app.get("/api/models")
async def models() -> dict[str, Any]:
    statuses = await providers.provider_status()
    bereikbaar = [status for status in statuses if status.reachable]
    if not bereikbaar:
        detail = "; ".join(status.detail for status in statuses if status.detail)
        raise HTTPException(status_code=503, detail=detail or "Geen provider bereikbaar.")
    return {
        "models": [model for status in bereikbaar for model in status.models],
        "default": statuses[0].default_model,
        "providers": _status_dicts(statuses),
    }


async def _event_stream(
    provider: providers.LLMProvider,
    model: str,
    upstream: list[dict[str, str]],
    temperature: float,
    *,
    sessie: AsyncSession | None = None,
    conversation_id: str | None = None,
    sources: list[dict[str, Any]] | None = None,
) -> AsyncIterator[str]:
    """Zet de stream van de provider om naar SSE-events."""
    produced = 0
    antwoord = ""

    async def bewaar(*, gestopt: bool = False) -> None:
        """Slaat het antwoord op; een fout hier mag de stream niet breken."""
        if sessie is None or conversation_id is None or not antwoord.strip():
            return
        try:
            await repository.add_message(
                sessie,
                conversation_id,
                "assistant",
                antwoord,
                stopped=gestopt,
                provider=provider.name,
                model=model,
                sources=json.dumps(sources, ensure_ascii=False) if sources else None,
            )
        except Exception:
            logger.exception("Kon het antwoord niet opslaan")

    try:
        yield _sse("start", {"model": model, "provider": provider.name})
        async for chunk in provider.stream(
            model,
            upstream,
            temperature=temperature,
            max_tokens=settings.max_tokens,
            timeout=settings.request_timeout,
        ):
            text = chunk.get("text") or ""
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
                        "provider": provider.name,
                        "chars": produced,
                        "eval_count": chunk.get("eval_count"),
                        "prompt_eval_count": chunk.get("prompt_eval_count"),
                        "total_duration_ms": chunk.get("total_duration_ms"),
                    },
                )
                return
        # Upstream sloot af zonder expliciete done-chunk.
        await bewaar()
        yield _sse("done", {"model": model, "provider": provider.name, "chars": produced})
    except asyncio.CancelledError:
        # Client stopte met streamen of verbrak de verbinding. De taak is al
        # geannuleerd, dus de opslag moet tegen die annulering beschermd worden;
        # anders gaat het deelantwoord verloren.
        logger.info("Chat-stream geannuleerd door de client.")
        with anyio.CancelScope(shield=True):
            await bewaar(gestopt=True)
        raise
    except ProviderError as exc:
        logger.warning("Provider-fout tijdens stream: %s", exc)
        yield _sse("error", {"message": str(exc)})
    except Exception as exc:
        logger.exception("Onverwachte fout tijdens stream")
        yield _sse("error", {"message": f"Onverwachte fout: {exc}"})


@app.post("/api/chat")
async def chat(
    payload: ChatRequest,
    sessie: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[None, Depends(begrens)] = None,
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

    alle_providers = providers.bouw_providers()
    provider = alle_providers.get(payload.provider or "ollama")
    if provider is None:
        raise HTTPException(
            status_code=400,
            detail=f"Onbekende provider '{payload.provider}'.",
        )
    model = (payload.model or provider.default_model).strip() or provider.default_model
    temperature = settings.temperature if payload.temperature is None else payload.temperature

    gesprek = None
    if payload.conversation_id is not None:
        gesprek = await repository.get_conversation(sessie, payload.conversation_id)
        if gesprek is None:
            raise HTTPException(status_code=404, detail="Gesprek niet gevonden.")

        if payload.regenerate:
            await repository.verwijder_laatste_antwoord(sessie, gesprek.id)
        else:
            is_nieuw = not await repository.heeft_berichten(sessie, gesprek.id)
            await repository.add_message(sessie, gesprek.id, "user", payload.messages[-1].content)
            if is_nieuw:
                gesprek.title = repository.titel_uit_bericht(payload.messages[-1].content)
            gesprek.model = model
            await sessie.commit()

    bronnen: list[dict[str, Any]] = []
    documentcontext = ""
    if payload.use_documents:
        stukken = await repository.alle_stukken(sessie)
        if stukken:
            try:
                query_vector = (await embed([payload.messages[-1].content]))[0]
            except EmbeddingError as fout:
                raise HTTPException(status_code=503, detail=str(fout)) from fout

            beste = rangschik(query_vector, stukken, aantal=settings.rag_chunks)
            documentcontext = "\n\n".join(
                f"[{stuk.document.name} #{stuk.positie}]\n{stuk.inhoud}" for stuk in beste
            )
            bronnen = [
                {
                    "document": stuk.document.name,
                    "positie": stuk.positie,
                    "snippet": stuk.inhoud[:240],
                }
                for stuk in beste
            ]

    upstream: list[dict[str, str]] = [{"role": "system", "content": settings.system_prompt}]
    if documentcontext:
        upstream.append(
            {
                "role": "system",
                "content": (
                    "Gebruik de volgende fragmenten uit de documenten waar dat relevant is "
                    "en verwijs naar de bron tussen blokhaken.\n\n" + documentcontext
                ),
            }
        )
    upstream.extend({"role": m.role, "content": m.content} for m in payload.messages)

    return StreamingResponse(
        _event_stream(
            provider,
            model,
            upstream,
            temperature,
            sessie=sessie,
            conversation_id=gesprek.id if gesprek is not None else None,
            sources=bronnen,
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
    if payload.title is None and payload.pinned is None and payload.model is None:
        raise HTTPException(
            status_code=400,
            detail="Geef minstens een titel, pin-status of model mee.",
        )
    gesprek = await repository.update_conversation(
        sessie,
        conversation_id,
        title=payload.title,
        pinned=payload.pinned,
        model=payload.model,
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


@app.post("/api/documents", response_model=DocumentOut, status_code=201)
async def upload_document(
    file: Annotated[UploadFile, File()],
    sessie: Annotated[AsyncSession, Depends(get_session)],
) -> Document:
    inhoud = await file.read()
    if len(inhoud) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=(
                f"Dit bestand is {len(inhoud) / 1_000_000:.1f} MB; het maximum is "
                f"{settings.max_upload_bytes / 1_000_000:.0f} MB."
            ),
        )

    try:
        tekst = lees_document(file.filename or "document.txt", inhoud)
    except DocumentError as fout:
        raise HTTPException(status_code=400, detail=str(fout)) from fout

    # Te lange tekst knippen we af; dat is vriendelijker dan het hele bestand weigeren.
    ingekort = len(tekst) > settings.max_document_chars
    if ingekort:
        tekst = tekst[: settings.max_document_chars]

    stukken = hak_in_stukken(tekst)
    try:
        vectoren = await embed(stukken)
    except EmbeddingError as fout:
        raise HTTPException(status_code=503, detail=str(fout)) from fout

    return await repository.add_document(
        sessie,
        file.filename or "document",
        len(inhoud),
        list(zip(stukken, vectoren, strict=True)),
        truncated=ingekort,
    )


@app.get("/api/documents", response_model=list[DocumentOut])
async def lijst_documenten(
    sessie: Annotated[AsyncSession, Depends(get_session)],
) -> list[Document]:
    return await repository.list_documents(sessie)


@app.delete("/api/documents/{document_id}", status_code=204)
async def verwijder_document(
    document_id: str,
    sessie: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    if not await repository.delete_document(sessie, document_id):
        raise HTTPException(status_code=404, detail="Document niet gevonden.")
    return Response(status_code=204)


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
