import logging
from collections.abc import Callable
from datetime import datetime

from suape.application.erros import FalhaNoEnvio
from suape.application.ports.evento_repository_port import EventoRepositoryPort
from suape.application.ports.notificador_port import NotificadorPort

log = logging.getLogger(__name__)


class EnviarAvisos:
    """Manda um e-mail por aluno com o que está pendente. O que falhar fica para depois."""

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
        for lote in await self._eventos.preparar_lotes():
            try:
                await self._notificador.enviar(lote)
            except FalhaNoEnvio as erro:
                log.error("Lote %s não enviado: %s", lote.id, erro)
                continue
            await self._eventos.marcar_enviado(lote.id, self._agora())
