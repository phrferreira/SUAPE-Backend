"""snapshots eventos ciclos

Revision ID: a26dfcea82b9
Revises: ba1675d1a132
Create Date: 2026-12-25 16:00:31.919801
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a26dfcea82b9"
down_revision: str | Sequence[str] | None = "ba1675d1a132"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ciclos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("iniciado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("terminado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("alunos", sa.Integer(), nullable=False),
        sa.Column("consultas", sa.Integer(), nullable=False),
        sa.Column("falhas", sa.Integer(), nullable=False),
        sa.Column("eventos", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ciclos")),
    )
    op.create_table(
        "eventos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("aluno_id", sa.Integer(), nullable=False),
        sa.Column("tipo_aviso", sa.String(length=40), nullable=False),
        sa.Column("entrega", sa.String(length=10), nullable=False),
        sa.Column("chave_unica", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "criado_em", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("lote", sa.String(length=32), nullable=True),
        sa.Column("enviado_em", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("entrega IN ('imediato', 'resumo')", name=op.f("ck_eventos_entrega")),
        sa.ForeignKeyConstraint(
            ["aluno_id"], ["alunos.id"], name=op.f("fk_eventos_aluno_id_alunos"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_eventos")),
        sa.UniqueConstraint("aluno_id", "chave_unica", name=op.f("uq_eventos_aluno_id")),
    )
    op.create_index(
        "ix_eventos_pendentes",
        "eventos",
        ["aluno_id"],
        unique=False,
        postgresql_where=sa.text("enviado_em IS NULL"),
    )
    op.create_table(
        "snapshots",
        sa.Column("aluno_id", sa.Integer(), nullable=False),
        sa.Column("fonte", sa.String(length=20), nullable=False),
        sa.Column("chave", sa.String(length=40), nullable=False),
        sa.Column(
            "dados", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.Column("consultado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("proxima_consulta", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["aluno_id"],
            ["alunos.id"],
            name=op.f("fk_snapshots_aluno_id_alunos"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("aluno_id", "fonte", "chave", name=op.f("pk_snapshots")),
    )


def downgrade() -> None:
    op.drop_table("snapshots")
    op.drop_index(
        "ix_eventos_pendentes", table_name="eventos", postgresql_where=sa.text("enviado_em IS NULL")
    )
    op.drop_table("eventos")
    op.drop_table("ciclos")
