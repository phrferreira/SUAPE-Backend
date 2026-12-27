"""termo e email pendente

Revision ID: d83b5a17f4c6
Revises: c41f7e90b2d5
Create Date: 2026-12-27 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d83b5a17f4c6"
down_revision: str | Sequence[str] | None = "c41f7e90b2d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("alunos", sa.Column("email_pendente", sa.String(length=320), nullable=True))
    op.add_column("alunos", sa.Column("email_pedido_em", sa.DateTime(timezone=True), nullable=True))
    op.add_column("alunos", sa.Column("termo_versao", sa.String(length=20), nullable=True))
    op.add_column("alunos", sa.Column("termo_aceito_em", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("alunos", "termo_aceito_em")
    op.drop_column("alunos", "termo_versao")
    op.drop_column("alunos", "email_pedido_em")
    op.drop_column("alunos", "email_pendente")
