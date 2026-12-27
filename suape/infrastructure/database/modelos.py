from datetime import date, datetime, time
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from suape.domain.aluno import HORA_RESUMO_PADRAO, StatusAluno
from suape.infrastructure.database.base import Base


class AlunoModelo(Base):
    __tablename__ = "alunos"
    __table_args__ = (
        CheckConstraint("status IN ('ativo', 'pausado', 'precisa_login')", name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    suap_user_id: Mapped[str] = mapped_column(String(64), unique=True)
    nome: Mapped[str] = mapped_column(String(255))
    # Vazio quando o SUAP não informa e-mail e o aluno ainda não digitou um
    email_aviso: Mapped[str | None] = mapped_column(String(320))
    # Só vira email_aviso quando o aluno abre o link enviado a ele
    email_pendente: Mapped[str | None] = mapped_column(String(320))
    email_pedido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Vazios em quem se cadastrou antes do termo: o worker espera o aceite
    termo_versao: Mapped[str | None] = mapped_column(String(20))
    termo_aceito_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), server_default=StatusAluno.ATIVO.value)
    hora_resumo: Mapped[time] = mapped_column(server_default=HORA_RESUMO_PADRAO.isoformat())
    # Dia, em Fortaleza, do último resumo montado: evita dois no mesmo dia
    ultimo_resumo: Mapped[date | None]
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TokenModelo(Base):
    __tablename__ = "tokens"

    aluno_id: Mapped[int] = mapped_column(
        ForeignKey("alunos.id", ondelete="CASCADE"), primary_key=True
    )
    access_token_cifrado: Mapped[str] = mapped_column(Text)
    refresh_token_cifrado: Mapped[str] = mapped_column(Text)
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PreferenciaModelo(Base):
    __tablename__ = "preferencias"

    aluno_id: Mapped[int] = mapped_column(
        ForeignKey("alunos.id", ondelete="CASCADE"), primary_key=True
    )
    tipo_aviso: Mapped[str] = mapped_column(String(40), primary_key=True)
    ativo: Mapped[bool] = mapped_column(server_default=true())


class SnapshotModelo(Base):
    __tablename__ = "snapshots"

    aluno_id: Mapped[int] = mapped_column(
        ForeignKey("alunos.id", ondelete="CASCADE"), primary_key=True
    )
    fonte: Mapped[str] = mapped_column(String(20), primary_key=True)
    # Período, id do diário ou "atual"
    chave: Mapped[str] = mapped_column(String(40), primary_key=True)
    # Vazios enquanto nenhuma consulta deu certo
    dados: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    consultado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    proxima_consulta: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class EventoModelo(Base):
    __tablename__ = "eventos"
    __table_args__ = (
        UniqueConstraint("aluno_id", "chave_unica"),
        CheckConstraint("entrega IN ('imediato', 'resumo')", name="entrega"),
        Index("ix_eventos_pendentes", "aluno_id", postgresql_where=text("enviado_em IS NULL")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    aluno_id: Mapped[int] = mapped_column(ForeignKey("alunos.id", ondelete="CASCADE"))
    tipo_aviso: Mapped[str] = mapped_column(String(40))
    entrega: Mapped[str] = mapped_column(String(10))
    chave_unica: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Os eventos do mesmo e-mail têm o mesmo lote
    lote: Mapped[str | None] = mapped_column(String(32))
    enviado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CicloModelo(Base):
    """Uma linha por ciclo do worker: mostra se ele está vivo e quantas consultas faz."""

    __tablename__ = "ciclos"

    id: Mapped[int] = mapped_column(primary_key=True)
    iniciado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    terminado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    alunos: Mapped[int]
    consultas: Mapped[int]
    falhas: Mapped[int]
    eventos: Mapped[int]
