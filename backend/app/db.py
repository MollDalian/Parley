"""Database: engine, sessiefabriek en de basis voor de modellen."""

from __future__ import annotations

import asyncio
import sqlite3
from collections.abc import AsyncIterator
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url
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


def make_engine(url: str | None = None) -> AsyncEngine:
    """Nieuwe engine; los te gebruiken in tests met een eigen database."""
    return create_async_engine(url or settings.database_url, future=True)


engine: AsyncEngine = make_engine()

session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine, expire_on_commit=False
)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI-dependency: één sessie per verzoek."""
    async with session_factory() as session:
        yield session


BACKEND_DIR = Path(__file__).resolve().parent.parent


def migrations_config(url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    # Via attributes: een URL kan een % bevatten (drive-letter) en dat is
    # voor ConfigParser interpolatie-syntax.
    config.attributes["database_url"] = url
    return config


def _sqlite_pad(url: str) -> Path | None:
    """Pad van een SQLite-database, of None voor andere databases."""
    parsed = make_url(url)
    if not parsed.drivername.startswith("sqlite") or not parsed.database:
        return None
    if parsed.database == ":memory:":
        return None
    return Path(parsed.database)


def _is_oude_database(url: str) -> bool:
    """Tabellen bestaan al, maar er is nog geen revisie vastgelegd.

    Dat is de situatie van een database die met ``create_all`` is gemaakt, en ook
    van een migratie die halverwege is afgebroken (lege ``alembic_version``).
    """
    pad = _sqlite_pad(url)
    if pad is None or not pad.exists():
        return False

    with sqlite3.connect(pad) as verbinding:
        tabellen = {
            rij[0]
            for rij in verbinding.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if "conversations" not in tabellen:
            return False
        if "alembic_version" not in tabellen:
            return True
        rij = verbinding.execute("SELECT version_num FROM alembic_version LIMIT 1").fetchone()

    return rij is None or not rij[0]


def upgrade_database(url: str) -> None:
    """Brengt de database naar de nieuwste revisie."""
    config = migrations_config(url)
    if _is_oude_database(url):
        # Bestaande database zonder revisie: eerst op de eerste revisie zetten,
        # anders probeert 0001 de tabellen opnieuw aan te maken.
        command.stamp(config, "0001")
    command.upgrade(config, "head")


async def init_db() -> None:
    """Draait de migraties bij het starten."""
    await asyncio.to_thread(upgrade_database, str(engine.url))


async def close_db() -> None:
    await engine.dispose()
