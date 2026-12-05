"""Provider and model per message.

This shows later which model gave each answer, and lets an answer be
regenerated with another model.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("provider", sa.String(length=50), nullable=True))
    op.add_column("messages", sa.Column("model", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "model")
    op.drop_column("messages", "provider")
