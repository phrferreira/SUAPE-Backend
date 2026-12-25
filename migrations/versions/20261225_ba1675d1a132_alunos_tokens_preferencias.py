"""alunos tokens preferencias

Revision ID: ba1675d1a132
Revises:
Create Date: 2026-12-25 15:23:17.930634
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "ba1675d1a132"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "alunos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("suap_user_id", sa.String(length=64), nullable=False),
        sa.Column("nome", sa.String(length=255), nullable=False),
        sa.Column("email_aviso", sa.String(length=320), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="ativo", nullable=False),
        sa.Column("hora_resumo", sa.Time(), server_default="07:00:00", nullable=False),
        sa.Column(
            "criado_em", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint(
            "status IN ('ativo', 'pausado', 'precisa_login')", name=op.f("ck_alunos_status")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alunos")),
        sa.UniqueConstraint("suap_user_id", name=op.f("uq_alunos_suap_user_id")),
    )
    op.create_table(
        "preferencias",
        sa.Column("aluno_id", sa.Integer(), nullable=False),
        sa.Column("tipo_aviso", sa.String(length=40), nullable=False),
        sa.Column("ativo", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.ForeignKeyConstraint(
            ["aluno_id"],
            ["alunos.id"],
            name=op.f("fk_preferencias_aluno_id_alunos"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("aluno_id", "tipo_aviso", name=op.f("pk_preferencias")),
    )
    op.create_table(
        "tokens",
        sa.Column("aluno_id", sa.Integer(), nullable=False),
        sa.Column("access_token_cifrado", sa.Text(), nullable=False),
        sa.Column("refresh_token_cifrado", sa.Text(), nullable=False),
        sa.Column("expira_em", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["aluno_id"], ["alunos.id"], name=op.f("fk_tokens_aluno_id_alunos"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("aluno_id", name=op.f("pk_tokens")),
    )


def downgrade() -> None:
    op.drop_table("tokens")
    op.drop_table("preferencias")
    op.drop_table("alunos")
