"""HTTP layer: health, models and the streaming chat endpoint."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal

import anyio
from fastapi import (
    Depends,
    FastAPI,
    File,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from . import __version__, db, providers, repository
from .chunking import split_into_chunks
from .cloud import CLOUD_SPECS, KEY_PATTERN, cloud_provider
from .config import settings
from .db import get_session
from .documents import DocumentError, read_document
from .embeddings import EmbeddingError, embed
from .models import Conversation, Document
from .providers import ProviderError
from .ratelimit import enforce_key_check_limit, enforce_rate_limit
from .schemas import (
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    ConversationUpdate,
    DocumentOut,
)
from .search import rank_chunks

logger = logging.getLogger("chat.api")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await db.init_db()
    yield
    await db.close_db()


app = FastAPI(title="Parley API", version=__version__, lifespan=lifespan)


@app.middleware("http")
async def security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Basic hygiene for a publicly reachable demo."""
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
    # Generous hard limit; the friendly limit runs through MAX_INPUT_CHARS.
    content: str = Field(min_length=1, max_length=50_000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1)
    model: str | None = None
    provider: str | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    # On regenerate the answer replaces the previous one instead of adding.
    regenerate: bool = False
    # Use the uploaded documents as context (RAG).
    use_documents: bool = False
    # With a conversation_id the conversation is tracked in the database.
    conversation_id: str | None = None


def _sse(event: str, data: dict[str, Any]) -> str:
    """One Server-Sent Event. JSON keeps newlines from breaking the frame."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def model_available(model: str, models: list[str]) -> bool:
    return providers.model_available(model, models)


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
    reachable = [status for status in statuses if status.reachable]

    payload: dict[str, Any] = {
        "status": "ok" if reachable else "degraded",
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
    if not reachable:
        payload["detail"] = (
            "; ".join(status.detail for status in statuses if status.detail)
            or "No provider is reachable."
        )
    elif not payload["model_available"]:
        payload["detail"] = ollama.detail
    return payload


@app.get("/api/models")
async def models() -> dict[str, Any]:
    statuses = await providers.provider_status()
    reachable = [status for status in statuses if status.reachable]
    if not reachable:
        detail = "; ".join(status.detail for status in statuses if status.detail)
        raise HTTPException(status_code=503, detail=detail or "No provider reachable.")
    return {
        "models": [model for status in reachable for model in status.models],
        "default": statuses[0].default_model,
        "providers": _status_dicts(statuses),
    }


def _user_key(provider: str, api_key: str | None) -> str:
    """The key from the request header. Error messages never repeat it."""
    label = CLOUD_SPECS[provider].label
    if not api_key:
        raise HTTPException(status_code=400, detail=f"Enter your API key for {label} first.")
    if not KEY_PATTERN.fullmatch(api_key):
        raise HTTPException(status_code=400, detail=f"The API key for {label} does not look valid.")
    return api_key


@app.get("/api/providers")
async def cloud_catalogue() -> list[dict[str, str]]:
    """The vendors a user can add with their own key."""
    return [
        {"name": spec.name, "label": spec.label, "key_url": spec.key_url}
        for spec in CLOUD_SPECS.values()
    ]


@app.get("/api/providers/{name}/models")
async def cloud_models(
    name: str,
    response: Response,
    x_provider_key: Annotated[str | None, Header()] = None,
    _: Annotated[None, Depends(enforce_key_check_limit)] = None,
) -> dict[str, Any]:
    """Check a key by fetching the models it gives access to."""
    if name not in CLOUD_SPECS:
        raise HTTPException(status_code=404, detail=f"Unknown provider '{name}'.")
    provider = cloud_provider(name, _user_key(name, x_provider_key))
    try:
        found = await provider.list_models()
    except ProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    response.headers["Cache-Control"] = "no-store"
    return {"models": found, "default_model": provider.default_model}


async def _event_stream(
    provider: providers.LLMProvider,
    model: str,
    upstream: list[dict[str, str]],
    temperature: float,
    *,
    session: AsyncSession | None = None,
    conversation_id: str | None = None,
    sources: list[dict[str, Any]] | None = None,
) -> AsyncIterator[str]:
    """Turn the provider stream into SSE events."""
    produced = 0
    answer = ""

    async def save(*, stopped: bool = False) -> None:
        """Save the answer; an error here must not break the stream."""
        if session is None or conversation_id is None or not answer.strip():
            return
        try:
            await repository.add_message(
                session,
                conversation_id,
                "assistant",
                answer,
                stopped=stopped,
                provider=provider.name,
                model=model,
                sources=json.dumps(sources, ensure_ascii=False) if sources else None,
            )
        except Exception:
            logger.exception("Could not save the answer")

    try:
        yield _sse("start", {"model": model, "provider": provider.name})
        async for chunk in provider.stream(
            model,
            upstream,
            temperature=temperature,
            max_tokens=provider.max_tokens or settings.max_tokens,
            timeout=settings.request_timeout,
        ):
            text = chunk.get("text") or ""
            if text:
                produced += len(text)
                answer += text
                yield _sse("delta", {"text": text})
            if chunk.get("done"):
                await save()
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
        # Upstream closed without an explicit done chunk.
        await save()
        yield _sse("done", {"model": model, "provider": provider.name, "chars": produced})
    except asyncio.CancelledError:
        # The client stopped streaming or dropped the connection. The task
        # is already cancelled, so the save must be shielded from that
        # cancellation; otherwise the partial answer is lost.
        logger.info("Chat stream cancelled by the client.")
        with anyio.CancelScope(shield=True):
            await save(stopped=True)
        raise
    except ProviderError as exc:
        logger.warning("Provider error during stream: %s", exc)
        yield _sse("error", {"message": str(exc)})
    except Exception as exc:
        logger.exception("Unexpected error during stream")
        yield _sse("error", {"message": f"Unexpected error: {exc}"})


def _check_chat_limits(payload: ChatRequest) -> None:
    if payload.messages[-1].role != "user":
        raise HTTPException(
            status_code=400,
            detail="The last message must be from the user.",
        )
    if len(payload.messages) > settings.max_messages:
        raise HTTPException(
            status_code=413,
            detail=f"Too many messages in the conversation (max {settings.max_messages}).",
        )

    total_chars = sum(len(m.content) for m in payload.messages)
    if total_chars > settings.max_input_chars:
        raise HTTPException(
            status_code=413,
            detail=(
                f"The conversation is too long ({total_chars} characters, "
                f"max {settings.max_input_chars}). Start a new conversation."
            ),
        )


@app.post("/api/chat")
async def chat(
    payload: ChatRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    _: Annotated[None, Depends(enforce_rate_limit)] = None,
    x_provider_key: Annotated[str | None, Header()] = None,
) -> StreamingResponse:
    _check_chat_limits(payload)

    name = payload.provider or "ollama"
    provider: providers.LLMProvider | None
    if name in CLOUD_SPECS:
        provider = cloud_provider(name, _user_key(name, x_provider_key))
    else:
        provider = providers.build_providers().get(name)
    if provider is None:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown provider '{payload.provider}'.",
        )
    model = (payload.model or provider.default_model).strip() or provider.default_model
    temperature = settings.temperature if payload.temperature is None else payload.temperature

    conversation = None
    if payload.conversation_id is not None:
        conversation = await repository.get_conversation(session, payload.conversation_id)
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")

        if payload.regenerate:
            await repository.delete_last_answer(session, conversation.id)
        else:
            is_new = not await repository.has_messages(session, conversation.id)
            await repository.add_message(
                session, conversation.id, "user", payload.messages[-1].content
            )
            if is_new:
                conversation.title = repository.title_from_message(payload.messages[-1].content)
            conversation.model = model
            conversation.provider = provider.name
            await session.commit()

    sources: list[dict[str, Any]] = []
    document_context = ""
    if payload.use_documents:
        chunks = await repository.all_chunks(session)
        if chunks:
            try:
                query_vector = (await embed([payload.messages[-1].content]))[0]
            except EmbeddingError as error:
                raise HTTPException(status_code=503, detail=str(error)) from error

            best = rank_chunks(query_vector, chunks, count=settings.rag_chunks)
            document_context = "\n\n".join(
                f"[{chunk.document.name} #{chunk.position}]\n{chunk.content}" for chunk in best
            )
            sources = [
                {
                    "document": chunk.document.name,
                    "position": chunk.position,
                    "snippet": chunk.content[:240],
                }
                for chunk in best
            ]

    upstream: list[dict[str, str]] = [{"role": "system", "content": settings.system_prompt}]
    if document_context:
        upstream.append(
            {
                "role": "system",
                "content": (
                    "Use the following excerpts from the documents where relevant "
                    "and cite the source in square brackets.\n\n" + document_context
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
            session=session,
            conversation_id=conversation.id if conversation is not None else None,
            sources=sources,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/conversations", response_model=ConversationOut, status_code=201)
async def create_conversation_endpoint(
    payload: ConversationCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Conversation:
    return await repository.create_conversation(session, title=payload.title, model=payload.model)


@app.get("/api/conversations", response_model=list[ConversationOut])
async def fetch_conversations(
    session: Annotated[AsyncSession, Depends(get_session)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Conversation]:
    return await repository.list_conversations(session, search=q, limit=limit, offset=offset)


@app.get("/api/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation_by_id(
    conversation_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Conversation:
    conversation = await repository.get_conversation_with_messages(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@app.patch("/api/conversations/{conversation_id}", response_model=ConversationOut)
async def update_conversation_endpoint(
    conversation_id: str,
    payload: ConversationUpdate,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Conversation:
    if payload.title is None and payload.pinned is None and payload.model is None:
        raise HTTPException(
            status_code=400,
            detail="Provide at least a title, pinned state or model.",
        )
    conversation = await repository.update_conversation(
        session,
        conversation_id,
        title=payload.title,
        pinned=payload.pinned,
        model=payload.model,
        provider=payload.provider,
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@app.delete("/api/conversations/{conversation_id}", status_code=204)
async def delete_conversation_endpoint(
    conversation_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    deleted = await repository.delete_conversation(session, conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return Response(status_code=204)


@app.get("/api/conversations/{conversation_id}/export")
async def export_conversation(
    conversation_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    export_format: Annotated[Literal["md", "json"], Query(alias="format")] = "md",
) -> Response:
    conversation = await repository.get_conversation_with_messages(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    filename = f"conversation-{conversation.id}.{export_format}"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}

    if export_format == "json":
        content = json.dumps(repository.as_json(conversation), ensure_ascii=False, indent=2)
        return Response(content, media_type="application/json", headers=headers)

    return Response(
        repository.as_markdown(conversation),
        media_type="text/markdown; charset=utf-8",
        headers=headers,
    )


@app.post("/api/documents", response_model=DocumentOut, status_code=201)
async def upload_document(
    file: Annotated[UploadFile, File()],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Document:
    content = await file.read()
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=(
                f"This file is {len(content) / 1_000_000:.1f} MB; the maximum is "
                f"{settings.max_upload_bytes / 1_000_000:.0f} MB."
            ),
        )

    try:
        text = read_document(file.filename or "document.txt", content)
    except DocumentError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    # Long text is truncated; friendlier than rejecting the whole file.
    truncated = len(text) > settings.max_document_chars
    if truncated:
        text = text[: settings.max_document_chars]

    chunks = split_into_chunks(text)
    try:
        vectors = await embed(chunks)
    except EmbeddingError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    return await repository.add_document(
        session,
        file.filename or "document",
        len(content),
        list(zip(chunks, vectors, strict=True)),
        truncated=truncated,
    )


@app.get("/api/documents", response_model=list[DocumentOut])
async def fetch_documents(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[Document]:
    return await repository.list_documents(session)


@app.delete("/api/documents/{document_id}", status_code=204)
async def delete_document_endpoint(
    document_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    if not await repository.delete_document(session, document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    return Response(status_code=204)


@app.get("/")
async def root() -> Response:
    """The built frontend in production; a pointer to the API in development."""
    index = settings.frontend_dist / "index.html"
    if index.is_file():
        return FileResponse(index, media_type="text/html")
    return JSONResponse(
        {
            "name": "Parley API",
            "version": __version__,
            "docs": "/docs",
            "frontend": "Start the frontend with: cd frontend && npm run dev",
        }
    )


def mount_frontend(application: FastAPI, dist: Path) -> bool:
    """Serve the built frontend when it exists (production, one port)."""
    if not dist.is_dir():
        return False
    application.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return True


mount_frontend(app, settings.frontend_dist)
