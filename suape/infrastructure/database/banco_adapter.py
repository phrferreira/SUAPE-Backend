import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from suape.application.ports.banco_port import BancoPort

log = logging.getLogger(__name__)


class BancoAdapter(BancoPort):
    def __init__(self, fabrica_sessao: async_sessionmaker[AsyncSession]) -> None:
        self._fabrica_sessao = fabrica_sessao

    async def esta_disponivel(self) -> bool:
        try:
            async with self._fabrica_sessao() as sessao:
                await sessao.execute(text("SELECT 1"))
        except (SQLAlchemyError, OSError):
            log.exception("Banco indisponível")
            return False
        return True
