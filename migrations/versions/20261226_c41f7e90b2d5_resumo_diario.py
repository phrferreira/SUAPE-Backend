"""resumo diario

Revision ID: c41f7e90b2d5
Revises: a26dfcea82b9
Create Date: 2026-12-26 16:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c41f7e90b2d5"
down_revision: str | Sequence[str] | None = "a26dfcea82b9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("alunos", sa.Column("ultimo_resumo", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("alunos", "ultimo_resumo")
