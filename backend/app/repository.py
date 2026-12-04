"""Databasebewerkingen voor gesprekken en berichten."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .models import Conversation, Document, DocumentChunk, Message

STANDAARD_TITEL = "Nieuw gesprek"
TITEL_LENGTE = 60


def nu() -> datetime:
    return datetime.now(timezone.utc)


def titel_uit_bericht(tekst: str) -> str:
    """Eerste regel van het bericht, ingekort tot een nette titel."""
    schoon = " ".join(tekst.split())
    if not schoon:
        return STANDAARD_TITEL
    if len(schoon) <= TITEL_LENGTE:
        return schoon
    return schoon[:TITEL_LENGTE].rstrip() + "…"


async def create_conversation(
    sessie: AsyncSession,
    *,
    title: str | None = None,
    model: str | None = None,
) -> Conversation:
    gesprek = Conversation(title=title or STANDAARD_TITEL, model=model)
    sessie.add(gesprek)
    await sessie.commit()
    await sessie.refresh(gesprek)
    return gesprek


async def list_conversations(
    sessie: AsyncSession,
    *,
    zoek: str | None = None,
    limiet: int = 50,
    offset: int = 0,
) -> list[Conversation]:
    stmt = select(Conversation).where(Conversation.deleted_at.is_(None))
    if zoek:
        patroon = f"%{zoek.strip()}%"
        stmt = stmt.where(
            Conversation.title.ilike(patroon)
            | Conversation.messages.any(Message.content.ilike(patroon))
        )
    stmt = (
        stmt.order_by(Conversation.pinned.desc(), Conversation.updated_at.desc())
        .limit(limiet)
        .offset(offset)
    )
    return list((await sessie.scalars(stmt)).all())


async def get_conversation(sessie: AsyncSession, conversation_id: str) -> Conversation | None:
    stmt = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.deleted_at.is_(None),
    )
    return await sessie.scalar(stmt)


async def get_conversation_met_berichten(
    sessie: AsyncSession, conversation_id: str
) -> Conversation | None:
    stmt = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(
            Conversation.id == conversation_id,
            Conversation.deleted_at.is_(None),
        )
    )
    return await sessie.scalar(stmt)


async def update_conversation(
    sessie: AsyncSession,
    conversation_id: str,
    *,
    title: str | None = None,
    pinned: bool | None = None,
    model: str | None = None,
) -> Conversation | None:
    gesprek = await get_conversation(sessie, conversation_id)
    if gesprek is None:
        return None
    if title is not None:
        gesprek.title = title
    if pinned is not None:
        gesprek.pinned = pinned
    if model is not None:
        gesprek.model = model
    await sessie.commit()
    await sessie.refresh(gesprek)
    return gesprek


async def delete_conversation(sessie: AsyncSession, conversation_id: str) -> bool:
    """Soft delete: het gesprek verdwijnt uit de lijst, de rijen blijven staan."""
    gesprek = await get_conversation(sessie, conversation_id)
    if gesprek is None:
        return False
    gesprek.deleted_at = nu()
    await sessie.commit()
    return True


async def list_messages(sessie: AsyncSession, conversation_id: str) -> list[Message]:
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
    )
    return list((await sessie.scalars(stmt)).all())


async def verwijder_laatste_antwoord(sessie: AsyncSession, conversation_id: str) -> bool:
    """Haalt het laatste antwoord weg, zodat opnieuw genereren geen duplicaat geeft."""
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(1)
    )
    laatste = await sessie.scalar(stmt)
    if laatste is None or laatste.role != "assistant":
        return False
    await sessie.delete(laatste)
    await sessie.commit()
    return True


async def heeft_berichten(sessie: AsyncSession, conversation_id: str) -> bool:
    stmt = select(Message.id).where(Message.conversation_id == conversation_id).limit(1)
    return (await sessie.scalar(stmt)) is not None


async def add_message(
    sessie: AsyncSession,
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
    bericht = Message(
        conversation_id=conversation_id,
        role=role,
        content=content,
        error=error,
        stopped=stopped,
        provider=provider,
        model=model,
        sources=sources,
    )
    sessie.add(bericht)
    gesprek = await sessie.get(Conversation, conversation_id)
    if gesprek is not None:
        gesprek.updated_at = nu()
    await sessie.commit()
    await sessie.refresh(bericht)
    return bericht


def als_markdown(gesprek: Conversation) -> str:
    regels = [f"# {gesprek.title}", ""]
    for bericht in gesprek.messages:
        auteur = "Jij" if bericht.role == "user" else "AI"
        regels.append(f"**{auteur}:**")
        regels.append("")
        regels.append(bericht.content.strip())
        regels.append("")
    return "\n".join(regels).rstrip() + "\n"


def als_json(gesprek: Conversation) -> dict[str, Any]:
    return {
        "id": gesprek.id,
        "title": gesprek.title,
        "model": gesprek.model,
        "pinned": gesprek.pinned,
        "created_at": gesprek.created_at.isoformat(),
        "updated_at": gesprek.updated_at.isoformat(),
        "messages": [
            {
                "role": bericht.role,
                "content": bericht.content,
                "created_at": bericht.created_at.isoformat(),
                "error": bericht.error,
                "stopped": bericht.stopped,
            }
            for bericht in gesprek.messages
        ],
    }


async def add_document(
    sessie: AsyncSession,
    naam: str,
    size: int,
    stukken: list[tuple[str, list[float]]],
    *,
    truncated: bool = False,
) -> Document:
    document = Document(name=naam, size=size, truncated=truncated)
    document.chunks = [
        DocumentChunk(positie=index, inhoud=tekst, embedding=json.dumps(vector))
        for index, (tekst, vector) in enumerate(stukken)
    ]
    sessie.add(document)
    await sessie.commit()
    # De chunks zijn lazy; binnen een async sessie expliciet bijladen.
    await sessie.refresh(document, attribute_names=["chunks"])
    return document


async def list_documents(sessie: AsyncSession) -> list[Document]:
    stmt = select(Document).order_by(Document.created_at.desc())
    return list((await sessie.scalars(stmt)).all())


async def delete_document(sessie: AsyncSession, document_id: str) -> bool:
    document = await sessie.get(Document, document_id)
    if document is None:
        return False
    await sessie.delete(document)
    await sessie.commit()
    return True


async def alle_stukken(sessie: AsyncSession) -> list[DocumentChunk]:
    stmt = select(DocumentChunk).options(selectinload(DocumentChunk.document))
    return list((await sessie.scalars(stmt)).all())
