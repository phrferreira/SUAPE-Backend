import logging
from collections.abc import Callable
from datetime import datetime

from suape.application.erros import FalhaNoEnvio
from suape.application.ports.evento_repository_port import EventoRepositoryPort
from suape.application.ports.notificador_port import NotificadorPort
from suape.domain.datas import FUSO

log = logging.getLogger(__name__)


class EnviarAvisos:
    """Manda os avisos e os resumos pendentes. O que falhar fica para depois."""

    def __init__(
        self,
        eventos: EventoRepositoryPort,
        notificador: NotificadorPort | None,
        agora: Callable[[], datetime],
    ) -> None:
        self._eventos = eventos
        self._notificador = notificador
        self._agora = agora

    async def executar(self) -> None:
        if self._notificador is None:
            return
        hoje = self._agora().astimezone(FUSO).replace(hour=0, minute=0, second=0, microsecond=0)
        for lote in await self._eventos.preparar_lotes(inicio_do_dia=hoje):
            try:
                await self._notificador.enviar(lote)
            except FalhaNoEnvio as erro:
                log.error("Lote %s não enviado: %s", lote.id, erro)
                continue
            await self._eventos.marcar_enviado(lote.id, self._agora())
