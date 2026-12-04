"""Test dat de migraties bestaande gegevens heel laten."""

from __future__ import annotations

import sqlite3

from alembic import command

from app import db
from app.db import migrations_config


def test_migratie_behoudt_bestaande_berichten(werkmap) -> None:
    url = f"sqlite+aiosqlite:///{(werkmap / 'migratie.db').as_posix()}"
    config = migrations_config(url)
    pad = werkmap / "migratie.db"

    # Oude versie: nog zonder provider/model op berichten.
    command.upgrade(config, "0001")

    with sqlite3.connect(pad) as verbinding:
        verbinding.execute(
            "INSERT INTO conversations (id, title, pinned, created_at, updated_at) "
            "VALUES ('c1', 'Test', 0, '2026-12-04', '2026-12-04')"
        )
        verbinding.execute(
            "INSERT INTO messages (id, conversation_id, role, content, created_at, stopped) "
            "VALUES ('m1', 'c1', 'user', 'Hoi', '2026-12-04', 0)"
        )

    command.upgrade(config, "head")

    with sqlite3.connect(pad) as verbinding:
        kolommen = {rij[1] for rij in verbinding.execute("PRAGMA table_info(messages)")}
        content = verbinding.execute("SELECT content FROM messages WHERE id = 'm1'").fetchone()

    assert {"provider", "model"} <= kolommen
    assert content == ("Hoi",)


def test_oude_database_zonder_alembic_wordt_gestempeld(werkmap) -> None:
    """Een database van vóór Alembic moet zonder dataverlies bijgewerkt worden."""
    from app.db import upgrade_database

    pad = werkmap / "oud.db"
    url = f"sqlite+aiosqlite:///{pad.as_posix()}"

    # Simuleer de oude situatie: tabellen zonder revisietabel.
    with sqlite3.connect(pad) as verbinding:
        verbinding.execute(
            "CREATE TABLE conversations (id VARCHAR(36) PRIMARY KEY, title VARCHAR(200) "
            "NOT NULL, model VARCHAR(100), pinned BOOLEAN NOT NULL DEFAULT 0, "
            "created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL, deleted_at DATETIME)"
        )
        verbinding.execute(
            "CREATE TABLE messages (id VARCHAR(36) PRIMARY KEY, conversation_id VARCHAR(36) "
            "NOT NULL, role VARCHAR(16) NOT NULL, content TEXT NOT NULL, "
            "created_at DATETIME NOT NULL, error TEXT, stopped BOOLEAN NOT NULL DEFAULT 0)"
        )
        verbinding.execute(
            "INSERT INTO conversations (id, title, created_at, updated_at) "
            "VALUES ('c1', 'Oud', '2026-12-04', '2026-12-04')"
        )
        verbinding.execute(
            "INSERT INTO messages (id, conversation_id, role, content, created_at) "
            "VALUES ('m1', 'c1', 'user', 'Bewaard', '2026-12-04')"
        )

    upgrade_database(url)

    with sqlite3.connect(pad) as verbinding:
        kolommen = {rij[1] for rij in verbinding.execute("PRAGMA table_info(messages)")}
        content = verbinding.execute("SELECT content FROM messages WHERE id = 'm1'").fetchone()

    assert {"provider", "model"} <= kolommen
    assert content == ("Bewaard",)


def test_sqlite_pad_negeert_andere_drivers() -> None:
    assert db._sqlite_pad("postgresql+asyncpg://gebruiker@localhost/db") is None


def test_sqlite_pad_negeert_memory() -> None:
    assert db._sqlite_pad("sqlite+aiosqlite:///:memory:") is None


def test_oude_database_check_negeert_onbestaand_pad(werkmap) -> None:
    url = f"sqlite+aiosqlite:///{(werkmap / 'bestaat-niet.db').as_posix()}"
    assert db._is_oude_database(url) is False


def test_afgebroken_migratie_met_lege_versietabel(werkmap) -> None:
    """Als alembic_version leeg is, moet de database alsnog gestempeld worden."""
    from app.db import upgrade_database

    pad = werkmap / "afgebroken.db"
    url = f"sqlite+aiosqlite:///{pad.as_posix()}"

    with sqlite3.connect(pad) as verbinding:
        verbinding.execute(
            "CREATE TABLE conversations (id VARCHAR(36) PRIMARY KEY, title VARCHAR(200) "
            "NOT NULL, model VARCHAR(100), pinned BOOLEAN NOT NULL DEFAULT 0, "
            "created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL, deleted_at DATETIME)"
        )
        verbinding.execute(
            "CREATE TABLE messages (id VARCHAR(36) PRIMARY KEY, conversation_id VARCHAR(36) "
            "NOT NULL, role VARCHAR(16) NOT NULL, content TEXT NOT NULL, "
            "created_at DATETIME NOT NULL, error TEXT, stopped BOOLEAN NOT NULL DEFAULT 0)"
        )
        verbinding.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")

    upgrade_database(url)

    with sqlite3.connect(pad) as verbinding:
        kolommen = {rij[1] for rij in verbinding.execute("PRAGMA table_info(messages)")}
        versie = verbinding.execute("SELECT version_num FROM alembic_version").fetchone()

    assert {"provider", "model"} <= kolommen
    assert versie == ("0005",)


def test_gemigreerde_database_is_niet_oud(werkmap) -> None:
    from app.db import upgrade_database

    pad = werkmap / "klaar.db"
    url = f"sqlite+aiosqlite:///{pad.as_posix()}"

    upgrade_database(url)
    upgrade_database(url)  # tweede keer is een no-op

    assert db._is_oude_database(url) is False


def test_database_zonder_gesprekken_is_niet_oud(werkmap) -> None:
    pad = werkmap / "leeg.db"
    url = f"sqlite+aiosqlite:///{pad.as_posix()}"

    with sqlite3.connect(pad) as verbinding:
        verbinding.execute("CREATE TABLE iets_anders (id INTEGER)")

    assert db._is_oude_database(url) is False
