"""Test that the migrations keep existing data intact."""

from __future__ import annotations

import sqlite3

from alembic import command

from app import db
from app.db import migrations_config


def test_migration_keeps_existing_messages(work_dir) -> None:
    url = f"sqlite+aiosqlite:///{(work_dir / 'migration.db').as_posix()}"
    config = migrations_config(url)
    path = work_dir / "migration.db"

    # Old version: no provider/model on messages yet.
    command.upgrade(config, "0001")

    with sqlite3.connect(path) as connection:
        connection.execute(
            "INSERT INTO conversations (id, title, pinned, created_at, updated_at) "
            "VALUES ('c1', 'Test', 0, '2026-12-04', '2026-12-04')"
        )
        connection.execute(
            "INSERT INTO messages (id, conversation_id, role, content, created_at, stopped) "
            "VALUES ('m1', 'c1', 'user', 'Hi', '2026-12-04', 0)"
        )

    command.upgrade(config, "head")

    with sqlite3.connect(path) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(messages)")}
        content = connection.execute("SELECT content FROM messages WHERE id = 'm1'").fetchone()

    assert {"provider", "model"} <= columns
    assert content == ("Hi",)


def test_legacy_database_without_alembic_is_stamped(work_dir) -> None:
    """A database from before Alembic must be upgraded without losing data."""
    from app.db import upgrade_database

    path = work_dir / "old.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"

    # Simulate the old situation: tables without a revision table.
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE conversations (id VARCHAR(36) PRIMARY KEY, title VARCHAR(200) "
            "NOT NULL, model VARCHAR(100), pinned BOOLEAN NOT NULL DEFAULT 0, "
            "created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL, deleted_at DATETIME)"
        )
        connection.execute(
            "CREATE TABLE messages (id VARCHAR(36) PRIMARY KEY, conversation_id VARCHAR(36) "
            "NOT NULL, role VARCHAR(16) NOT NULL, content TEXT NOT NULL, "
            "created_at DATETIME NOT NULL, error TEXT, stopped BOOLEAN NOT NULL DEFAULT 0)"
        )
        connection.execute(
            "INSERT INTO conversations (id, title, created_at, updated_at) "
            "VALUES ('c1', 'Old', '2026-12-04', '2026-12-04')"
        )
        connection.execute(
            "INSERT INTO messages (id, conversation_id, role, content, created_at) "
            "VALUES ('m1', 'c1', 'user', 'Preserved', '2026-12-04')"
        )

    upgrade_database(url)

    with sqlite3.connect(path) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(messages)")}
        content = connection.execute("SELECT content FROM messages WHERE id = 'm1'").fetchone()

    assert {"provider", "model"} <= columns
    assert content == ("Preserved",)


def test_sqlite_path_ignores_other_drivers() -> None:
    assert db._sqlite_path("postgresql+asyncpg://user@localhost/db") is None


def test_sqlite_path_ignores_memory() -> None:
    assert db._sqlite_path("sqlite+aiosqlite:///:memory:") is None


def test_legacy_check_ignores_missing_path(work_dir) -> None:
    url = f"sqlite+aiosqlite:///{(work_dir / 'does-not-exist.db').as_posix()}"
    assert db._is_legacy_database(url) is False


def test_interrupted_migration_with_empty_version_table(work_dir) -> None:
    """If alembic_version is empty, the database must still be stamped."""
    from app.db import upgrade_database

    path = work_dir / "interrupted.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"

    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE conversations (id VARCHAR(36) PRIMARY KEY, title VARCHAR(200) "
            "NOT NULL, model VARCHAR(100), pinned BOOLEAN NOT NULL DEFAULT 0, "
            "created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL, deleted_at DATETIME)"
        )
        connection.execute(
            "CREATE TABLE messages (id VARCHAR(36) PRIMARY KEY, conversation_id VARCHAR(36) "
            "NOT NULL, role VARCHAR(16) NOT NULL, content TEXT NOT NULL, "
            "created_at DATETIME NOT NULL, error TEXT, stopped BOOLEAN NOT NULL DEFAULT 0)"
        )
        connection.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")

    upgrade_database(url)

    with sqlite3.connect(path) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(messages)")}
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()

    assert {"provider", "model"} <= columns
    assert version == ("0006",)


def test_migrated_database_is_not_legacy(work_dir) -> None:
    from app.db import upgrade_database

    path = work_dir / "done.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"

    upgrade_database(url)
    upgrade_database(url)  # the second time is a no-op

    assert db._is_legacy_database(url) is False


def test_database_without_conversations_is_not_legacy(work_dir) -> None:
    path = work_dir / "empty.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"

    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE something_else (id INTEGER)")

    assert db._is_legacy_database(url) is False
