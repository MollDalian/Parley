"""Tests voor de databasesessie-dependency."""

from __future__ import annotations

import asyncio

from app.db import get_session


def test_get_session_levert_een_sessie(db_fabriek) -> None:
    async def scenario() -> None:
        sessies = [session async for session in get_session()]
        assert len(sessies) == 1

    asyncio.run(scenario())
