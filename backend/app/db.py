"""Database: engine, sessiefabriek en de basis voor de modellen."""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from .config import settings


class Base(DeclarativeBase):
    """Basisklasse voor alle ORM-modellen."""


def maak_engine(url: str | None = None) -> AsyncEngine:
    """Nieuwe engine; los te gebruiken in tests met een eigen database."""
    return create_async_engine(url or settings.database_url, future=True)


engine: AsyncEngine = maak_engine()

session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine, expire_on_commit=False
)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI-dependency: één sessie per verzoek."""
    async with session_factory() as sessie:
        yield sessie


async def init_db() -> None:
    """Maakt de tabellen aan als ze nog niet bestaan."""
    from . import models  # noqa: F401  (registreert de modellen bij Base)

    async with engine.begin() as verbinding:
        await verbinding.run_sync(Base.metadata.create_all)


async def sluit_db() -> None:
    await engine.dispose()
