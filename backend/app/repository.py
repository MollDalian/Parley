"""Database operations for conversations and messages."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .models import Conversation, Document, DocumentChunk, Message

DEFAULT_TITLE = "New conversation"
TITLE_LENGTH = 60


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def title_from_message(text: str) -> str:
    """First line of the message, trimmed into a tidy title."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return DEFAULT_TITLE
    if len(cleaned) <= TITLE_LENGTH:
        return cleaned
    return cleaned[:TITLE_LENGTH].rstrip() + "…"


async def create_conversation(
    session: AsyncSession,
    *,
    title: str | None = None,
    model: str | None = None,
) -> Conversation:
    conversation = Conversation(title=title or DEFAULT_TITLE, model=model)
    session.add(conversation)
    await session.commit()
    await session.refresh(conversation)
    return conversation


async def list_conversations(
    session: AsyncSession,
    *,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Conversation]:
    stmt = select(Conversation).where(Conversation.deleted_at.is_(None))
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Conversation.title.ilike(pattern)
            | Conversation.messages.any(Message.content.ilike(pattern))
        )
    stmt = (
        stmt.order_by(Conversation.pinned.desc(), Conversation.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.scalars(stmt)).all())


async def get_conversation(session: AsyncSession, conversation_id: str) -> Conversation | None:
    stmt = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.deleted_at.is_(None),
    )
    return await session.scalar(stmt)


async def get_conversation_with_messages(
    session: AsyncSession, conversation_id: str
) -> Conversation | None:
    stmt = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(
            Conversation.id == conversation_id,
            Conversation.deleted_at.is_(None),
        )
    )
    return await session.scalar(stmt)


async def update_conversation(
    session: AsyncSession,
    conversation_id: str,
    *,
    title: str | None = None,
    pinned: bool | None = None,
    model: str | None = None,
    provider: str | None = None,
) -> Conversation | None:
    conversation = await get_conversation(session, conversation_id)
    if conversation is None:
        return None
    if title is not None:
        conversation.title = title
    if pinned is not None:
        conversation.pinned = pinned
    if model is not None:
        conversation.model = model
    if provider is not None:
        conversation.provider = provider
    await session.commit()
    await session.refresh(conversation)
    return conversation


async def delete_conversation(session: AsyncSession, conversation_id: str) -> bool:
    """Soft delete: the conversation disappears from the list, the rows stay."""
    conversation = await get_conversation(session, conversation_id)
    if conversation is None:
        return False
    conversation.deleted_at = utc_now()
    await session.commit()
    return True


async def list_messages(session: AsyncSession, conversation_id: str) -> list[Message]:
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
    )
    return list((await session.scalars(stmt)).all())


async def delete_last_answer(session: AsyncSession, conversation_id: str) -> bool:
    """Remove the last answer, so regenerating does not create a duplicate."""
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(1)
    )
    last = await session.scalar(stmt)
    if last is None or last.role != "assistant":
        return False
    await session.delete(last)
    await session.commit()
    return True


async def has_messages(session: AsyncSession, conversation_id: str) -> bool:
    stmt = select(Message.id).where(Message.conversation_id == conversation_id).limit(1)
    return (await session.scalar(stmt)) is not None


async def add_message(
    session: AsyncSession,
    conversation_id: str,
    role: str,
    content: str,
    *,
    error: str | None = None,
    stopped: bool = False,
    provider: str | None = None,
    model: str | None = None,
    sources: str | None = None,
) -> Message:
    message = Message(
        conversation_id=conversation_id,
        role=role,
        content=content,
        error=error,
        stopped=stopped,
        provider=provider,
        model=model,
        sources=sources,
    )
    session.add(message)
    conversation = await session.get(Conversation, conversation_id)
    if conversation is not None:
        conversation.updated_at = utc_now()
    await session.commit()
    await session.refresh(message)
    return message


def as_markdown(conversation: Conversation) -> str:
    lines = [f"# {conversation.title}", ""]
    for message in conversation.messages:
        author = "You" if message.role == "user" else "AI"
        lines.append(f"**{author}:**")
        lines.append("")
        lines.append(message.content.strip())
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def as_json(conversation: Conversation) -> dict[str, Any]:
    return {
        "id": conversation.id,
        "title": conversation.title,
        "model": conversation.model,
        "pinned": conversation.pinned,
        "created_at": conversation.created_at.isoformat(),
        "updated_at": conversation.updated_at.isoformat(),
        "messages": [
            {
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at.isoformat(),
                "error": message.error,
                "stopped": message.stopped,
            }
            for message in conversation.messages
        ],
    }


async def add_document(
    session: AsyncSession,
    name: str,
    size: int,
    chunks: list[tuple[str, list[float]]],
    *,
    truncated: bool = False,
) -> Document:
    document = Document(name=name, size=size, truncated=truncated)
    document.chunks = [
        DocumentChunk(position=index, content=text, embedding=json.dumps(vector))
        for index, (text, vector) in enumerate(chunks)
    ]
    session.add(document)
    await session.commit()
    # The chunks are lazy; load them explicitly inside an async session.
    await session.refresh(document, attribute_names=["chunks"])
    return document


async def list_documents(session: AsyncSession) -> list[Document]:
    stmt = select(Document).order_by(Document.created_at.desc())
    return list((await session.scalars(stmt)).all())


async def delete_document(session: AsyncSession, document_id: str) -> bool:
    document = await session.get(Document, document_id)
    if document is None:
        return False
    await session.delete(document)
    await session.commit()
    return True


async def all_chunks(session: AsyncSession) -> list[DocumentChunk]:
    stmt = select(DocumentChunk).options(selectinload(DocumentChunk.document))
    return list((await session.scalars(stmt)).all())
