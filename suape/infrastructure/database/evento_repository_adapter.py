from collections.abc import Sequence
from datetime import datetime
from itertools import groupby
from uuid import uuid4

from sqlalchemy import case, delete, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from suape.application.ports.evento_repository_port import EventoRepositoryPort, Lote
from suape.domain.aluno import StatusAluno
from suape.domain.evento import Entrega, Evento
from suape.domain.tipo_aviso import TipoAviso
from suape.infrastructure.database.modelos import AlunoModelo, EventoModelo


async def inserir_eventos(
    sessao: AsyncSession,
    aluno_id: int,
    eventos: Sequence[Evento],
    criado_em: datetime | None = None,
) -> int:
    """Usa a transação de quem chama e devolve quantos entraram: chave repetida é ignorada."""
    if not eventos:
        return 0
    data = {"criado_em": criado_em} if criado_em else {}
    inseridos = await sessao.scalars(
        insert(EventoModelo)
        .values(
            [
                {
                    "aluno_id": aluno_id,
                    "tipo_aviso": evento.tipo,
                    "entrega": evento.entrega.value,
                    "chave_unica": evento.chave_unica,
                    "payload": evento.payload,
                    **data,
                }
                for evento in eventos
            ]
        )
        .on_conflict_do_nothing()
        .returning(EventoModelo.id)
    )
    return len(inseridos.all())


class EventoRepositoryAdapter(EventoRepositoryPort):
    def __init__(self, fabrica_sessao: async_sessionmaker[AsyncSession]) -> None:
        self._fabrica_sessao = fabrica_sessao

    async def preparar_lotes(self, inicio_do_dia: datetime) -> list[Lote]:
        # Quem pausou só recebe quando voltar; quem não tem e-mail, quando informar um
        prontos = (
            EventoModelo.enviado_em.is_(None),
            or_(
                EventoModelo.entrega == Entrega.IMEDIATO.value,
                EventoModelo.criado_em >= inicio_do_dia,
            ),
            EventoModelo.aluno_id == AlunoModelo.id,
            AlunoModelo.status != StatusAluno.PAUSADO.value,
            AlunoModelo.email_aviso.is_not(None),
        )
        async with self._fabrica_sessao.begin() as sessao:
            sem_lote = await sessao.execute(
                select(EventoModelo.aluno_id, EventoModelo.entrega)
                .distinct()
                .where(*prontos, EventoModelo.lote.is_(None))
            )
            for aluno_id, entrega in sem_lote.all():
                await sessao.execute(
                    update(EventoModelo)
                    .where(
                        *prontos,
                        EventoModelo.lote.is_(None),
                        EventoModelo.entrega == entrega,
                        AlunoModelo.id == aluno_id,
                    )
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
        return Lote(
            id=lote_id, aluno_id=linhas[0][0].aluno_id, nome=nome, email=email, eventos=eventos
        )

    async def marcar_enviado(self, lote_id: str, quando: datetime) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            await sessao.execute(
                update(EventoModelo).where(EventoModelo.lote == lote_id).values(enviado_em=quando)
            )

    async def chaves_enviadas(self, aluno_id: int, tipo: TipoAviso) -> set[str]:
        async with self._fabrica_sessao() as sessao:
            chaves = await sessao.scalars(
                select(EventoModelo.chave_unica).where(
                    EventoModelo.aluno_id == aluno_id,
                    EventoModelo.tipo_aviso == tipo.value,
                    EventoModelo.enviado_em.is_not(None),
                )
            )
            return set(chaves)

    async def salvar_resumo(self, aluno_id: int, eventos: Sequence[Evento], agora: datetime) -> int:
        async with self._fabrica_sessao.begin() as sessao:
            marcado = await sessao.scalar(
                update(AlunoModelo)
                .where(
                    AlunoModelo.id == aluno_id,
                    or_(
                        AlunoModelo.ultimo_resumo.is_(None),
                        AlunoModelo.ultimo_resumo < agora.date(),
                    ),
                )
                .values(ultimo_resumo=agora.date())
                .returning(AlunoModelo.id)
            )
            if marcado is None:
                return 0
            # Sem isto, a chave de um lembrete que não saiu impediria de montá-lo de novo
            await sessao.execute(
                delete(EventoModelo).where(
                    EventoModelo.aluno_id == aluno_id,
                    EventoModelo.entrega == Entrega.RESUMO.value,
                    EventoModelo.enviado_em.is_(None),
                )
            )
            return await inserir_eventos(sessao, aluno_id, eventos, criado_em=agora)

    async def apagar_anteriores_a(self, limite: datetime, limite_frequencia: datetime) -> None:
        frequencia = EventoModelo.tipo_aviso == TipoAviso.FREQUENCIA_BAIXA.value
        async with self._fabrica_sessao.begin() as sessao:
            await sessao.execute(
                delete(EventoModelo).where(
                    EventoModelo.criado_em < case((frequencia, limite_frequencia), else_=limite)
                )
            )
