from collections.abc import Collection, Sequence
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from suape.application.ports.snapshot_repository_port import Fotos, SnapshotRepositoryPort
from suape.domain.evento import Evento
from suape.domain.fonte import Fonte
from suape.domain.snapshot import Snapshot
from suape.infrastructure.database.evento_repository_adapter import inserir_eventos
from suape.infrastructure.database.modelos import SnapshotModelo

CHAVE_PRIMARIA = [SnapshotModelo.aluno_id, SnapshotModelo.fonte, SnapshotModelo.chave]


class SnapshotRepositoryAdapter(SnapshotRepositoryPort):
    def __init__(self, fabrica_sessao: async_sessionmaker[AsyncSession]) -> None:
        self._fabrica_sessao = fabrica_sessao

    async def obter(self, aluno_id: int) -> Fotos:
        async with self._fabrica_sessao() as sessao:
            modelos = await sessao.scalars(
                select(SnapshotModelo).where(SnapshotModelo.aluno_id == aluno_id)
            )
            return {
                (Fonte(m.fonte), m.chave): Snapshot(
                    fonte=Fonte(m.fonte),
                    chave=m.chave,
                    dados=m.dados,
                    consultado_em=m.consultado_em,
                    proxima_consulta=m.proxima_consulta,
                )
                for m in modelos
            }

    async def salvar(
        self, aluno_id: int, anterior: Snapshot | None, novo: Snapshot, eventos: Sequence[Evento]
    ) -> bool:
        campos = {
            "dados": novo.dados,
            "consultado_em": novo.consultado_em,
            "proxima_consulta": novo.proxima_consulta,
        }
        lida_em = anterior.consultado_em if anterior else None
        async with self._fabrica_sessao.begin() as sessao:
            gravada = await sessao.scalar(
                insert(SnapshotModelo)
                .values(aluno_id=aluno_id, fonte=novo.fonte.value, chave=novo.chave, **campos)
                .on_conflict_do_update(
                    index_elements=CHAVE_PRIMARIA,
                    set_=campos,
                    where=SnapshotModelo.consultado_em.is_not_distinct_from(lida_em),
                )
                .returning(SnapshotModelo.aluno_id)
            )
            if gravada is None:
                return False
            await inserir_eventos(sessao, aluno_id, eventos)
        return True

    async def adiar(self, aluno_id: int, fonte: Fonte, chave: str, ate: datetime) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            await sessao.execute(
                insert(SnapshotModelo)
                .values(aluno_id=aluno_id, fonte=fonte.value, chave=chave, proxima_consulta=ate)
                .on_conflict_do_update(
                    index_elements=CHAVE_PRIMARIA, set_={"proxima_consulta": ate}
                )
            )

    async def apagar(self, aluno_id: int, fontes: Collection[Fonte]) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            await sessao.execute(
                delete(SnapshotModelo).where(
                    SnapshotModelo.aluno_id == aluno_id,
                    SnapshotModelo.fonte.in_([fonte.value for fonte in fontes]),
                )
            )
