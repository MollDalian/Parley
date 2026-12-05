"""Database: engine, session factory and the base for the models."""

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
    """Base class for all ORM models."""


def make_engine(url: str | None = None) -> AsyncEngine:
    """New engine; usable on its own in tests with a separate database."""
    return create_async_engine(url or settings.database_url, future=True)


engine: AsyncEngine = make_engine()

session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine, expire_on_commit=False
)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one session per request."""
    async with session_factory() as session:
        yield session


BACKEND_DIR = Path(__file__).resolve().parent.parent


def migrations_config(url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    # Via attributes: a URL can contain a % (drive letter) and that is
    # ConfigParser interpolation syntax.
    config.attributes["database_url"] = url
    return config


def _sqlite_path(url: str) -> Path | None:
    """Path of a SQLite database, or None for other databases."""
    parsed = make_url(url)
    if not parsed.drivername.startswith("sqlite") or not parsed.database:
        return None
    if parsed.database == ":memory:":
        return None
    return Path(parsed.database)


def _is_legacy_database(url: str) -> bool:
    """Tables already exist, but no revision has been recorded yet.

    That is the situation of a database created with ``create_all``, and
    also of a migration that was interrupted (empty ``alembic_version``).
    """
    path = _sqlite_path(url)
    if path is None or not path.exists():
        return False

    with sqlite3.connect(path) as connection:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if "conversations" not in tables:
            return False
        if "alembic_version" not in tables:
            return True
        row = connection.execute("SELECT version_num FROM alembic_version LIMIT 1").fetchone()

    return row is None or not row[0]


def upgrade_database(url: str) -> None:
    """Bring the database to the latest revision."""
    config = migrations_config(url)
    if _is_legacy_database(url):
        # Existing database without a revision: stamp it on the first revision first,
        # otherwise 0001 tries to create the tables again.
        command.stamp(config, "0001")
    command.upgrade(config, "head")


async def init_db() -> None:
    """Run the migrations at startup."""
    await asyncio.to_thread(upgrade_database, str(engine.url))


async def close_db() -> None:
    await engine.dispose()
