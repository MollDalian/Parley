"""Engelse kolomnamen voor document_chunks en bronnen.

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

    # Opgeslagen bronnen gebruiken de sleutel "positie"; die gaat mee naar "position".
    verbinding = op.get_bind()
    rijen = verbinding.execute(
        sa.text("SELECT id, sources FROM messages WHERE sources IS NOT NULL")
    ).fetchall()
    for bericht_id, sources in rijen:
        try:
            bronnen = json.loads(sources)
        except ValueError:
            continue
        vernieuwd = [
            {
                "document": bron.get("document"),
                "position": bron.get("position", bron.get("positie")),
                "snippet": bron.get("snippet"),
            }
            for bron in bronnen
        ]
        verbinding.execute(
            sa.text("UPDATE messages SET sources = :sources WHERE id = :id"),
            {"sources": json.dumps(vernieuwd), "id": bericht_id},
        )


def downgrade() -> None:
    verbinding = op.get_bind()
    rijen = verbinding.execute(
        sa.text("SELECT id, sources FROM messages WHERE sources IS NOT NULL")
    ).fetchall()
    for bericht_id, sources in rijen:
        try:
            bronnen = json.loads(sources)
        except ValueError:
            continue
        vernieuwd = [
            {
                "document": bron.get("document"),
                "positie": bron.get("position", bron.get("positie")),
                "snippet": bron.get("snippet"),
            }
            for bron in bronnen
        ]
        verbinding.execute(
            sa.text("UPDATE messages SET sources = :sources WHERE id = :id"),
            {"sources": json.dumps(vernieuwd), "id": bericht_id},
        )

    op.alter_column("document_chunks", "position", new_column_name="positie")
    op.alter_column("document_chunks", "content", new_column_name="inhoud")
