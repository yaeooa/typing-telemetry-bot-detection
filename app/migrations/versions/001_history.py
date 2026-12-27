"""Создание истории предсказаний."""

import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.create_table(
        "history",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("probability", sa.Float, nullable=False),
        sa.Column("label", sa.String, nullable=False),
    )


def downgrade():
    op.drop_table("history")
