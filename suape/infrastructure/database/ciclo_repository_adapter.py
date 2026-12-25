from dataclasses import asdict
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from suape.application.ports.ciclo_repository_port import CicloRepositoryPort, ResumoCiclo
from suape.infrastructure.database.modelos import CicloModelo


class CicloRepositoryAdapter(CicloRepositoryPort):
    def __init__(self, fabrica_sessao: async_sessionmaker[AsyncSession]) -> None:
        self._fabrica_sessao = fabrica_sessao

    async def registrar(self, resumo: ResumoCiclo, terminado_em: datetime) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            sessao.add(CicloModelo(**asdict(resumo), terminado_em=terminado_em))

    async def ultimo_termino(self) -> datetime | None:
        async with self._fabrica_sessao() as sessao:
            return await sessao.scalar(select(func.max(CicloModelo.terminado_em)))

    async def apagar_anteriores_a(self, limite: datetime) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            await sessao.execute(delete(CicloModelo).where(CicloModelo.terminado_em < limite))
