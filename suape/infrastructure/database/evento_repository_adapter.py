from collections.abc import Sequence
from datetime import datetime
from itertools import groupby
from uuid import uuid4

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from suape.application.ports.evento_repository_port import EventoRepositoryPort, Lote
from suape.domain.aluno import StatusAluno
from suape.domain.evento import Entrega, Evento
from suape.infrastructure.database.modelos import AlunoModelo, EventoModelo


async def inserir_eventos(sessao: AsyncSession, aluno_id: int, eventos: Sequence[Evento]) -> None:
    """Usa a transação de quem chama. Um evento com a mesma chave é ignorado."""
    if not eventos:
        return
    await sessao.execute(
        insert(EventoModelo)
        .values(
            [
                {
                    "aluno_id": aluno_id,
                    "tipo_aviso": evento.tipo,
                    "entrega": evento.entrega.value,
                    "chave_unica": evento.chave_unica,
                    "payload": evento.payload,
                }
                for evento in eventos
            ]
        )
        .on_conflict_do_nothing()
    )


class EventoRepositoryAdapter(EventoRepositoryPort):
    def __init__(self, fabrica_sessao: async_sessionmaker[AsyncSession]) -> None:
        self._fabrica_sessao = fabrica_sessao

    async def preparar_lotes(self) -> list[Lote]:
        # Quem pausou só recebe quando voltar; quem não tem e-mail, quando informar um
        prontos = (
            EventoModelo.enviado_em.is_(None),
            EventoModelo.entrega == Entrega.IMEDIATO.value,
            EventoModelo.aluno_id == AlunoModelo.id,
            AlunoModelo.status != StatusAluno.PAUSADO.value,
            AlunoModelo.email_aviso.is_not(None),
        )
        async with self._fabrica_sessao.begin() as sessao:
            sem_lote = await sessao.scalars(
                select(EventoModelo.aluno_id)
                .distinct()
                .where(*prontos, EventoModelo.lote.is_(None))
            )
            for aluno_id in sem_lote.all():
                await sessao.execute(
                    update(EventoModelo)
                    .where(*prontos, EventoModelo.lote.is_(None), AlunoModelo.id == aluno_id)
                    .values(lote=uuid4().hex)
                    .execution_options(synchronize_session=False)
                )
            linhas = await sessao.execute(
                select(EventoModelo, AlunoModelo.nome, AlunoModelo.email_aviso)
                .where(*prontos)
                .order_by(EventoModelo.lote, EventoModelo.id)
            )
            return [
                self._montar(lote_id, list(grupo))
                for lote_id, grupo in groupby(linhas, key=lambda linha: linha[0].lote)
            ]

    @staticmethod
    def _montar(lote_id: str, linhas: list) -> Lote:
        _, nome, email = linhas[0]
        eventos = [
            Evento(m.tipo_aviso, m.chave_unica, m.payload, Entrega(m.entrega)) for m, _, _ in linhas
        ]
        return Lote(id=lote_id, nome=nome, email=email, eventos=eventos)

    async def marcar_enviado(self, lote_id: str, quando: datetime) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            await sessao.execute(
                update(EventoModelo).where(EventoModelo.lote == lote_id).values(enviado_em=quando)
            )

    async def apagar_anteriores_a(self, limite: datetime) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            await sessao.execute(delete(EventoModelo).where(EventoModelo.criado_em < limite))
