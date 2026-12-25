from collections.abc import Callable
from datetime import datetime, timedelta

from suape.application.ports.ciclo_repository_port import CicloRepositoryPort


class VerificarWorker:
    """Diz se o worker terminou um ciclo há pouco tempo."""

    def __init__(
        self, ciclos: CicloRepositoryPort, limite: timedelta, agora: Callable[[], datetime]
    ) -> None:
        self._ciclos = ciclos
        self._limite = limite
        self._agora = agora

    async def executar(self) -> bool:
        ultimo = await self._ciclos.ultimo_termino()
        return ultimo is not None and self._agora() - ultimo <= self._limite
