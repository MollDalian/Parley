"""Tests for the database session dependency."""

from __future__ import annotations

import asyncio

from app.db import get_session


def test_get_session_yields_session(db_factory) -> None:
    async def scenario() -> None:
        sessions = [session async for session in get_session()]
        assert len(sessions) == 1

    asyncio.run(scenario())
