"""English column names for document_chunks and sources.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-04
"""

from __future__ import annotations

import json

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("document_chunks", "inhoud", new_column_name="content")
    op.alter_column("document_chunks", "positie", new_column_name="position")

    # Stored sources use the key "positie"; it moves to "position" as well.
    connection = op.get_bind()
    rows = connection.execute(
        sa.text("SELECT id, sources FROM messages WHERE sources IS NOT NULL")
    ).fetchall()
    for message_id, sources in rows:
        try:
            items = json.loads(sources)
        except ValueError:
            continue
        updated = [
            {
                "document": item.get("document"),
                "position": item.get("position", item.get("positie")),
                "snippet": item.get("snippet"),
            }
            for item in items
        ]
        connection.execute(
            sa.text("UPDATE messages SET sources = :sources WHERE id = :id"),
            {"sources": json.dumps(updated), "id": message_id},
        )


def downgrade() -> None:
    connection = op.get_bind()
    rows = connection.execute(
        sa.text("SELECT id, sources FROM messages WHERE sources IS NOT NULL")
    ).fetchall()
    for message_id, sources in rows:
        try:
            items = json.loads(sources)
        except ValueError:
            continue
        updated = [
            {
                "document": item.get("document"),
                "positie": item.get("position", item.get("positie")),
                "snippet": item.get("snippet"),
            }
            for item in items
        ]
        connection.execute(
            sa.text("UPDATE messages SET sources = :sources WHERE id = :id"),
            {"sources": json.dumps(updated), "id": message_id},
        )

    op.alter_column("document_chunks", "position", new_column_name="positie")
    op.alter_column("document_chunks", "content", new_column_name="inhoud")
